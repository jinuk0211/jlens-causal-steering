"""Neuron-level core path of the cn256 push (cptn_1223 follow-up, written 2026-12-23).

Question: which neurons and heads, kept alone with the push's effect while every other neuron and head goes back to its value in the
run without the push, still produce the pushed decision.

Remove      = take the base-run value (no push) at positions >= w0. Positions before w0 are the same in both runs. Zeroing the other
              neurons is not used: it breaks the model, so it says nothing about the push.
Components  MLP neurons: the input of down_proj (the push is an offset sign * scale / ||w_j|| on each pool neuron j in the window,
              the same vector as eq. push, so it lives on the pool neurons themselves). Attention heads: the input columns of o_proj
              (full attention) or out_proj (Gated DeltaNet); exact, as the projection is linear.
Semantics   a replaced head changes the attention output that the same block's MLP reads. cptn_trace.py replaces attn only in the
              block output (the block's MLP still reads the kept attention), so the part-level path re-evaluated here (path_part)
              can differ from the trace's own path-only number (trace_rec); both are stored.
Candidates  --cand all (default): every neuron and head from the first pushed block up. --cand path: only those inside the part-level
              path of cptn_trace.py (attn -> all heads of the block, mlp:pool -> its pool neurons, mlp:rest -> all other neurons of the
              block) plus every pool neuron. Non-candidates are always at base. Blocks below the first pushed layer are untouched
              (identical in both runs). Each core component records whether it lies in the part-level path (in_path).
Ranking     attribution patching: s_c = sum_t grad(margin)_ct * (own_ct - base_ct), one forward + backward with per-block
              checkpointing. Ranking only: every claim below is a forward pass.
Search      top-K kept, the rest at base; the smallest K that holds the decision (margin > hold * pushed margin, hold = 0.5, so the
              core is not a set that only just crosses 0; "hit" = margin > 0 is stored as well) on a doubling grid, then a three-way
              bisection to 2%. Round 2 re-ranks at the round-1 core and searches again; the smaller core is kept. Then (block, kind)
              groups are dropped one at a time, weakest first, while the decision holds.
Controls    at the final core, same count per (block, part): random components x3; the components with the largest change
              (activation only); the core without its pool neurons. Sanity: all candidates; the part-level path alone.
Spans       the core kept in one token span only; the core cut in one span only.
Readout     J-lens words of each core neuron's write vector, signed by the direction of its change (the end the push writes more),
              and of each core head's mean change. CPU, fp32, same convention as cptn_flow.py.
Usage (box): AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home \
               python cptn_core.py UNITS.json.gz TRACE_ROWS.jsonl OUT.jsonl [--n 38] [--bs 2]
             python cptn_core.py --selftest     small random Qwen3.5 model on CPU: exactness checks and the whole loop
"""
import argparse
import gzip
import json
import math
import os
import random
import sys
import time
from functools import partial
from pathlib import Path

import torch
import torch.utils.checkpoint as tuc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_search as S  # noqa: E402
import cptn_trace as CT  # noqa: E402

LOSS_SCALE = 16.0  # 256 overflows the fp16 backward on the 4B model (12-23); 16 gives max |grad| ~ 5 at the probes
MAXM = 60.0
TOPW, TOPS, NREAD = 8, 5, 200
PARTN = {0: "pool", 1: "rest", 2: "head"}

log = CT.log


class Core:
    def __init__(self, model, bs=2):
        self.model, self.bs = model, bs
        lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
        self.lm, self.layers = lm, lm.layers
        self.L = len(self.layers)
        self.dev = model.get_input_embeddings().weight.device
        self.I = self.layers[0].mlp.down_proj.in_features
        self.kinds, self.H, self.hd, self.oproj = [], [], [], []
        for i, b in enumerate(self.layers):
            lin = getattr(b, "block_type", None) == "linear_attention" or not hasattr(b, "self_attn")
            if lin:
                m = b.linear_attn
                H, hd, op = m.num_v_heads, m.head_v_dim, m.out_proj
            else:
                m = b.self_attn
                H, hd, op = m.config.num_attention_heads, m.head_dim, m.o_proj
            assert op.in_features == H * hd, (i, op.in_features, H, hd)
            self.kinds.append("linear" if lin else "full")
            self.H.append(H)
            self.hd.append(hd)
            self.oproj.append(op)
            b.mlp.down_proj.register_forward_pre_hook(self._hook(i, 0))
            op.register_forward_pre_hook(self._hook(i, 1))
        self.mode, self.push, self.nfwd = None, False, 0
        self.check, self.nbig = None, 0
        self.km, self.spm, self.probe, self.diff = {}, None, {}, {}

    # ---- unit and candidates -------------------------------------------------------------------------------------------------
    def set_unit(self, ids, w0, w1, spans, pos_tok, neg_tok, spec):
        n = len(ids)
        self.ids, self.n, self.w0, self.w1, self.T = list(ids), n, w0, w1, n - w0
        ps = torch.zeros(self.T, dtype=torch.long)
        for k, (s, e) in enumerate(spans):
            ps[s - w0:e - w0] = k
        self.posspan, self.S, self.spans = ps.to(self.dev), len(spans), [list(s) for s in spans]
        self.pos = torch.tensor(list(pos_tok), device=self.dev)
        self.neg = torch.tensor(list(neg_tok), device=self.dev)
        spec = CT.norm_spec(spec)
        self.pidx, self.poff, self.pool = [None] * self.L, [None] * self.L, [set() for _ in range(self.L)]
        for l, js in spec["pool"].items():
            W = self.layers[l].mlp.down_proj.weight
            jl = [int(j[0]) for j in js]
            assert len(set(jl)) == len(jl), l
            sg = torch.tensor([float(j[1]) for j in js], device=W.device)
            ji = torch.tensor(jl, device=W.device)
            self.pidx[l] = ji
            self.poff[l] = (sg * float(spec["scale"][l]) / W[:, ji].float().norm(dim=0).clamp_min(1e-6)).to(W.dtype)
            self.pool[l] = set(jl)
        self.lmin = min(l for l in range(self.L) if self.pidx[l] is not None)
        self.base, self.own = {}, {}
        self.checked, self.nbig = False, 0

    def dim(self, l, g):
        return self.I if g == 0 else self.H[l] * self.hd[l]

    def set_candidates(self, comps):
        """comps: list of (l, g, j); g 0 = MLP neuron j, g 1 = head j."""
        comps = sorted(set((int(l), int(g), int(j)) for l, g, j in comps))
        assert all(l >= self.lmin for l, _, _ in comps)
        self.comps = comps
        self.Nc = len(comps)
        self.part = torch.tensor([2 if g == 1 else (0 if j in self.pool[l] else 1) for l, g, j in comps])
        self.sel = {}
        for k, (l, g, j) in enumerate(comps):
            self.sel.setdefault((l, g), ([], []))
            self.sel[(l, g)][0].append(k)
            self.sel[(l, g)][1].append(j)
        self.sel = {key: (torch.tensor(a), torch.tensor(b, device=self.dev)) for key, (a, b) in self.sel.items()}
        self.group = {}
        for k, (l, g, j) in enumerate(comps):
            self.group.setdefault((l, int(self.part[k])), []).append(k)
        self.group = {key: torch.tensor(v) for key, v in self.group.items()}

    def path_candidates(self, path):
        comps = []
        for l in range(self.lmin, self.L):
            if path[l][0]:
                comps += [(l, 1, h) for h in range(self.H[l])]
            if path[l][3]:
                comps += [(l, 0, j) for j in range(self.I) if j not in self.pool[l]]
            if self.pidx[l] is not None:
                comps += [(l, 0, j) for j in self.pool[l]]
        return comps

    def all_candidates(self):
        comps = []
        for l in range(self.lmin, self.L):
            comps += [(l, 1, h) for h in range(self.H[l])] + [(l, 0, j) for j in range(self.I)]
        return comps

    def path_keep(self, path):
        k = torch.zeros(self.Nc, dtype=torch.bool)
        for i, (l, g, j) in enumerate(self.comps):
            p = int(self.part[i])
            k[i] = bool(path[l][0]) if p == 2 else (bool(path[l][1]) if p == 0 else bool(path[l][3]))
        return k

    # ---- hooks ---------------------------------------------------------------------------------------------------------------
    def _hook(self, l, g):
        def f(mod, args):
            if self.mode is None:
                return None
            x = args[0]
            if g == 0 and self.push and self.pidx[l] is not None:
                x = x.clone()
                x[:, self.w0:self.w1, self.pidx[l]] += self.poff[l]
            if l < self.lmin:
                return None
            w0 = self.w0
            if self.mode == "cap":
                if self.push:  # own is read only by magnitude() and words(): kept on the CPU (12-23, OOM on the longest unit)
                    self.own[(l, g)] = x[0, w0:].detach().to("cpu", copy=True)
                else:
                    self.base[(l, g)] = x[0, w0:].detach().clone()
                return (x,)
            base = self.base[(l, g)]
            tail = x[:, w0:]
            km = self.km.get((l, g))
            if km is None:
                new = base[None].expand(x.shape[0], -1, -1)
            else:
                new = torch.where(km[:, None, :] & self.spm[:, :, None], tail, base[None])
            if self.mode == "grad" and (l, g) in self.probe:
                self.diff[(l, g)] = (tail[0] - base).detach().cpu()
                new = new + self.probe[(l, g)][None]
            return (torch.cat([x[:, :w0], new], 1),)
        return f

    def _set_cfg(self, keeps, spans):
        B = len(keeps)
        K = torch.stack(keeps)
        self.km = {}
        for (l, g), (fi, js) in self.sel.items():
            kv = K[:, fi].to(self.dev)
            if g == 0:
                m = torch.zeros(B, self.I, dtype=torch.bool, device=self.dev)
                m[:, js] = kv
            else:
                h = torch.zeros(B, self.H[l], dtype=torch.bool, device=self.dev)
                h[:, js] = kv
                m = h.repeat_interleave(self.hd[l], dim=1)
            self.km[(l, g)] = m
        sp = torch.stack([torch.as_tensor(s, dtype=torch.bool) for s in spans]).to(self.dev)
        self.spm = sp[:, self.posspan]

    def _margin(self, logits):
        lp = torch.log_softmax(logits[:, -1].float(), -1)
        return torch.logsumexp(lp[:, self.pos], -1) - torch.logsumexp(lp[:, self.neg], -1)

    def _run(self, B):
        return self.model(input_ids=torch.tensor([self.ids] * B, device=self.dev), use_cache=False, logits_to_keep=1)

    def capture(self, push):
        self.mode, self.push = "cap", push
        try:
            with torch.no_grad():
                o = self._run(1)
        finally:
            self.mode = None
        self.nfwd += 1
        return float(self._margin(o.logits)[0])

    @torch.inference_mode()
    def _forward(self, keeps, spans):
        self._set_cfg(keeps, spans)
        self.mode, self.push = "run", True
        try:
            o = self._run(len(keeps))
        finally:
            self.mode, self.km, self.spm = None, {}, None
        self.nfwd += 1
        return self._margin(o.logits).float().cpu().tolist()

    def margins(self, keeps, spans=None):
        allsp = [True] * self.S
        spans = spans or [allsp] * len(keeps)
        out, i = [], 0
        while i < len(keeps):
            b = self.bs
            try:
                out += self._forward(keeps[i:i + b], spans[i:i + b])
            except torch.cuda.OutOfMemoryError:
                if self.bs == 1:
                    raise
                self.bs = max(1, self.bs // 2)
                torch.cuda.empty_cache()
                log(f"out of memory: batch size lowered to {self.bs}")
                continue
            i += b
        for m in out:
            if not math.isfinite(m):
                raise RuntimeError(f"margin is not finite: {m}")
            if abs(m) >= MAXM:
                # 12-23: real, not hardware. With the components that oppose the push reset to base, top-K margins reach ~60
                # (unit 4: K 131072 -> 60.43, same at bs 1 and 2, weights intact). Verify the weights instead of stopping.
                if self.check is not None and not self.checked:
                    self.check(f"margin {m:.2f}")
                    self.checked = True
                self.nbig += 1
        return out

    def rec(self, m):
        return (m - self.m0) / (self.m1 - self.m0)

    # ---- attribution ---------------------------------------------------------------------------------------------------------
    def _ckpt(self, on):
        for b in self.layers:
            if on:
                b.gradient_checkpointing = True
                b._gradient_checkpointing_func = partial(tuc.checkpoint, use_reentrant=False)
            else:
                b.gradient_checkpointing = False
            b.training = on

    def attribution(self, keep, ckpt=True, scale=LOSS_SCALE):
        for sc in (scale, scale / 4, scale / 16):
            try:
                return self._attribution(keep, ckpt, sc)
            except FloatingPointError as e:
                log(f"{e}; retrying with a smaller loss scale")
        raise RuntimeError("attribution is not finite at any loss scale")

    def _attribution(self, keep, ckpt, scale):
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        dt = self.layers[0].mlp.down_proj.weight.dtype
        self.probe = {key: torch.zeros(self.T, self.dim(*key), device=self.dev, dtype=dt, requires_grad=True) for key in self.sel}
        self.diff = {}
        self._set_cfg([keep], [[True] * self.S])
        self.mode, self.push = "grad", True
        if ckpt:
            self._ckpt(True)
        try:
            with torch.enable_grad():
                o = self._run(1)
                m = self._margin(o.logits)[0]
                (m * scale).backward()
        finally:
            self.mode, self.km, self.spm = None, {}, None
            if ckpt:
                self._ckpt(False)
        self.nfwd += 3
        s = torch.zeros(self.Nc)
        for (l, g), (fi, js) in self.sel.items():
            G = self.probe[(l, g)].grad
            if G is None:
                continue
            prod = G.float() * self.diff[(l, g)].to(G.device).float()
            v = prod.sum(0) if g == 0 else prod.view(self.T, self.H[l], self.hd[l]).sum((0, 2))
            s[fi] = (v[js] / scale).cpu()
        self.probe, self.diff = {}, {}
        if not torch.isfinite(s).all():
            raise FloatingPointError(f"attribution not finite at loss scale {scale}")
        return s, float(m.detach())

    def magnitude(self):
        mag = torch.zeros(self.Nc)
        for (l, g), (fi, js) in self.sel.items():
            d = (self.own[(l, g)].to(self.dev).float() - self.base[(l, g)].float())
            if g == 0:
                wn = self.layers[l].mlp.down_proj.weight.float().norm(dim=0)
                v = d.abs().sum(0) * wn
            else:
                Wo = self.oproj[l].weight.float()
                H, hd = self.H[l], self.hd[l]
                v = torch.stack([(d[:, h * hd:(h + 1) * hd] @ Wo[:, h * hd:(h + 1) * hd].T).norm(dim=1).sum() for h in range(H)])
            mag[fi] = v[js].cpu()
        return mag

    # ---- search --------------------------------------------------------------------------------------------------------------
    def topk(self, order, K):
        k = torch.zeros(self.Nc, dtype=torch.bool)
        k[order[:K]] = True
        return k

    def search(self, score):
        order = torch.argsort(score, descending=True)
        Nc = self.Nc
        grid = sorted({min(Nc, 2 ** i) for i in range(int(math.log2(Nc)) + 2)})
        ms = self.margins([self.topk(order, K) for K in grid])
        curve = [[K, round(m, 4)] for K, m in zip(grid, ms)]
        hits = [K for K, m in zip(grid, ms) if m > self.tau]
        if not hits:
            return None
        hi = min(hits)
        lo = max([K for K in grid if K < hi] or [0])
        mhi = dict(zip(grid, ms))[hi]
        while hi - lo > max(1, int(0.02 * hi)):
            pts = sorted({max(lo + 1, lo + (hi - lo) // 3), max(lo + 1, lo + 2 * (hi - lo) // 3)} - {hi})
            r = self.margins([self.topk(order, K) for K in pts])
            curve += [[K, round(m, 4)] for K, m in zip(pts, r)]
            nh = [(K, m) for K, m in zip(pts, r) if m > self.tau]
            if nh:
                hi, mhi = min(nh)
            nlo = max([lo] + [K for K, m in zip(pts, r) if m <= self.tau and K < hi])
            if (nlo, hi) == (lo, hi) and not nh:
                break
            lo = nlo
        return {"K": hi, "margin": round(mhi, 4), "keep": self.topk(order, hi), "curve": sorted(curve)}

    def prune(self, keep, score):
        cur = keep.clone()
        groups = [(key, idx[cur[idx]]) for key, idx in self.group.items()]
        groups = [(key, idx) for key, idx in groups if len(idx)]
        groups.sort(key=lambda t: float(score[t[1]].sum()))
        dropped, m_last = [], None
        for key, idx in groups:
            trial = cur.clone()
            trial[idx] = False
            if not trial.any():
                continue
            m = self.margins([trial])[0]
            if m > self.tau:
                cur, m_last = trial, m
                dropped.append([key[0], PARTN[key[1]], int(len(idx))])
        return cur, dropped, m_last

    def matched(self, keep, rank=None, seed=0):
        """Same count per (block, part) as keep: random (rank None) or the top of rank within each group."""
        rng = random.Random(seed)
        out = torch.zeros(self.Nc, dtype=torch.bool)
        for key, idx in self.group.items():
            c = int(keep[idx].sum())
            if not c:
                continue
            if rank is None:
                pick = rng.sample(idx.tolist(), c)
            else:
                pick = idx[torch.argsort(rank[idx], descending=True)[:c]].tolist()
            out[pick] = True
        return out

    # ---- readout -------------------------------------------------------------------------------------------------------------
    def words(self, R, keep, score, tok):
        comps = [i for i in torch.nonzero(keep).flatten().tolist()]
        comps.sort(key=lambda i: -float(score[i]))
        out = []
        dcache = {}

        def delta(key):
            if key not in dcache:
                dcache.clear()
                dcache[key] = self.own[key].to(self.dev).float() - self.base[key].float()
            return dcache[key]

        for i in sorted(comps, key=lambda i: self.comps[i][:2]):
            l, g, j = self.comps[i]
            d = delta((l, g))
            e = {"l": l, "g": g, "j": j, "part": PARTN[int(self.part[i])], "s": round(float(score[i]), 5),
                 "in_path": bool(self.inpath[i])}
            if g == 0:
                dj = d[:, j]
                e["dspan"] = [round(float(dj[(self.posspan == k)].mean()), 5) for k in range(self.S)]
                e["dsum"] = round(float(dj.sum()), 4)
            else:
                hd = self.hd[l]
                Wo = self.oproj[l].weight.float()[:, j * hd:(j + 1) * hd]
                wr = d[:, j * hd:(j + 1) * hd] @ Wo.T
                e["mean_d"] = d[:, j * hd:(j + 1) * hd].mean(0)
                e["dspan"] = [round(float(wr[(self.posspan == k)].mean(0).norm()), 5) for k in range(self.S)]
            out.append(e)
        dcache.clear()
        out.sort(key=lambda e: -e["s"])
        if R is not None:
            top = out[:NREAD]
            V = []
            for e in top:
                l, g, j = e["l"], e["g"], e["j"]
                if g == 0:
                    v = self.layers[l].mlp.down_proj.weight[:, j].float() * (1.0 if e["dsum"] >= 0 else -1.0)
                else:
                    hd = self.hd[l]
                    v = self.oproj[l].weight.float()[:, j * hd:(j + 1) * hd] @ e["mean_d"]
                V.append((l, v.cpu()))
            for e, ro in zip(top, R.readout(V, self.pos.tolist(), self.neg.tolist(), tok)):
                e.update(ro)
        for e in out:
            e.pop("mean_d", None)
        return out


class Reader:
    """J-lens readout on CPU in fp32: (W_U * g) @ J_l @ v, centred over the vocabulary (cptn_flow.py convention)."""

    def __init__(self, model, J, threads=16):
        torch.set_num_threads(threads)
        lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
        g = lm.norm.weight.detach().cpu().float()
        gw = g if g.abs().mean() > 0.5 else 1 + g
        self.WUg = model.lm_head.weight.detach().cpu().float() * gw[None, :]
        self.J = {int(l): t.float().cpu() for l, t in J.items()}
        self.cache = {}

    def readout(self, V, pos, neg, tok):
        out = []
        for l, v in V:
            vf = self.J[l] @ v if l in self.J else v
            sc = self.WUg @ vf
            m = float(sc[pos].mean() - sc[neg].mean())
            sc = sc - sc.mean()
            w = [self._w(t, tok) for t in sc.topk(TOPW).indices.tolist()]
            s = [self._w(t, tok) for t in (-sc).topk(TOPS).indices.tolist()]
            out.append({"w": w, "sw": s, "m": round(m, 4)})
        return out

    def _w(self, t, tok):
        if t not in self.cache:
            self.cache[t] = tok.decode([t]) if tok is not None else str(t)
        return self.cache[t]


def run_unit(C, u, trow, a, R=None, tok=None):
    t0 = time.time()
    n0 = C.nfwd
    ids = [int(x) for x in u["ids"]]
    w0, w1 = int(u["w0"]), int(u["w1"])
    spans = trow.get("spans") or u.get("spans") or CT.default_spans(w0, w1, len(ids), a.kcommit)
    C.set_unit(ids, w0, w1, spans, u["pos_tok"], u["neg_tok"], u["spec"])
    p = trow["pool"]
    path = p["path"]
    row = {"uid": u["uid"], "n_tok": len(ids), "w0": w0, "w1": w1, "spans": spans, "entry": p["entry"],
           "neg_str": u.get("neg_str"), "pos_str": u.get("pos_str")}
    C.m0 = C.capture(False)
    C.m1 = C.capture(True)
    C.tau = a.hold * C.m1
    row.update(m0=round(C.m0, 4), m1=round(C.m1, 4), m0_trace=p["m0"], m1_trace=p["m1"], tau=round(C.tau, 4))
    if not (C.m1 > 0 > C.m0):
        row["skip"] = "no_flip_here"
        return row
    C.set_candidates(C.path_candidates(path) if a.cand == "path" else C.all_candidates())
    row["cand"] = a.cand
    row["n_cand"] = {PARTN[k]: int((C.part == k).sum()) for k in range(3)}
    allk = torch.ones(C.Nc, dtype=torch.bool)
    pk = C.path_keep(path)
    C.inpath = pk
    ms = C.margins([allk, pk])
    tr = p["controls"]["path"]["rec"]
    row["start"] = {"margin": round(ms[0], 4), "rec": round(C.rec(ms[0]), 4), "hit": ms[0] > 0}
    row["path_part"] = {"margin": round(ms[1], 4), "rec": round(C.rec(ms[1]), 4), "hit": ms[1] > 0, "trace_rec": tr}
    if ms[0] <= 0:
        row["skip"] = "start_not_held"
        return row
    mag = C.magnitude()
    rounds, best = [], None
    s1, _ = C.attribution(allk)
    r1 = C.search(s1)
    score = s1
    if r1 is not None:
        rounds.append({"K": r1["K"], "margin": r1["margin"], "curve": r1["curve"]})
        best = (r1, s1)
        s2, _ = C.attribution(r1["keep"])
        r2 = C.search(s2)
        if r2 is not None:
            rounds.append({"K": r2["K"], "margin": r2["margin"], "curve": r2["curve"]})
            if r2["K"] <= r1["K"]:
                best = (r2, s2)
    row["rounds"] = rounds
    if best is None:
        row["skip"] = "no_core"
        return row
    r, score = best
    core, dropped, mp = C.prune(r["keep"], score)
    m_core = mp if mp is not None else r["margin"]
    row["pruned"] = dropped
    row["core"] = {"n": int(core.sum()), "by_part": {PARTN[k]: int((core & (C.part == k)).sum()) for k in range(3)},
                   "margin": round(m_core, 4), "rec": round(C.rec(m_core), 4),
                   "frac": round(float(core.sum()) / C.Nc, 6), "in_path": int((core & pk).sum())}
    seed = int(u.get("seed", 0)) + 1223
    ctl = [C.matched(core, None, seed + k) for k in range(a.nrand)] + [C.matched(core, mag), core & (C.part != 0)]
    cm = C.margins(ctl)
    f = lambda m: {"margin": round(m, 4), "rec": round(C.rec(m), 4), "hit": m > 0, "hold": m > C.tau}
    row["controls"] = {"random": [f(m) for m in cm[:a.nrand]], "magnitude": f(cm[a.nrand]), "no_pool": f(cm[a.nrand + 1])}
    only = [[k == s for k in range(C.S)] for s in range(C.S)]
    cut = [[k != s for k in range(C.S)] for s in range(C.S)]
    sm = C.margins([core] * (2 * C.S), only + cut)
    row["spans_core"] = {"only": [f(m) for m in sm[:C.S]], "cut": [f(m) for m in sm[C.S:]]}
    row["comps"] = C.words(R, core, score, tok)
    row.update(n_forward=C.nfwd - n0, sec=round(time.time() - t0, 1), n_big_margin=C.nbig)
    C.base, C.own = {}, {}
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units", nargs="?")
    ap.add_argument("rows", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--n", type=int, default=38)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--kcommit", type=int, default=8)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--no-read", dest="no_read", action="store_true")
    ap.add_argument("--cand", choices=("all", "path"), default="all")
    ap.add_argument("--hold", type=float, default=0.5, help="the core must keep margin > hold * pushed margin")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    if a.selftest:
        return selftest(a)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "1":
        raise SystemExit("Refusing to run: set CUDA_VISIBLE_DEVICES=1 (GPU 0 of this box has silent VRAM bit-flips)")
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    from huggingface_hub import hf_hub_download
    from run_cn256_gpu1 import verify_checksum, weight_checksum
    Z = json.load(gzip.open(a.units, "rt", encoding="utf-8"))
    if Z["meta"]["model"] != AB.MODEL or Z["meta"]["rev"] != AB.REV:
        raise SystemExit("model mismatch")
    rows = {}
    for x in open(a.rows, encoding="utf-8"):
        if x.strip():
            r = json.loads(x)
            if "path" in r.get("pool", {}):
                rows[r["uid"]] = r
    tok, model = AB.load()
    ck0 = weight_checksum(model)
    log(f"weight checksum recorded: lm_head={ck0['lm_head']}")
    C = Core(model, bs=a.bs)
    C.check = lambda why: verify_checksum(ck0, weight_checksum(model), why)
    R = None
    if not a.no_read:
        lz = torch.load(hf_hub_download(AB.LENS_REPO, AB.LENS_FILE, revision=AB.LENS_REV), map_location="cpu", weights_only=True)
        R = Reader(model, lz["J"], a.threads)
        log(f"lens loaded: {len(R.J)} layers")
    out = Path(a.out)
    done = set()
    if out.exists():
        done = {json.loads(x)["uid"] for x in out.open(encoding="utf-8") if x.strip()}
    units = [u for u in Z["units"] if u["uid"] in rows]
    log(f"{len(units)} traced units, {len(done)} already in {out.name}; target {a.n}; bs {C.bs}")
    k = len(done)
    with out.open("a", encoding="utf-8") as fh:
        for u in units:
            if k >= a.n:
                break
            if u["uid"] in done:
                continue
            verify_checksum(ck0, weight_checksum(model), f"before {u['uid']}")
            try:
                row = run_unit(C, u, rows[u["uid"]], a, R, tok)
            except torch.cuda.OutOfMemoryError as e:
                row = {"uid": u["uid"], "error": "out of memory: " + str(e)[:300]}
                C.base, C.own = {}, {}
                torch.cuda.empty_cache()
            verify_checksum(ck0, weight_checksum(model), f"after {u['uid']}")
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            k += 1
            if "error" in row or "skip" in row:
                log(f"{k} {u['uid']}: {row.get('error') or row.get('skip')} (m0 {row.get('m0')}, m1 {row.get('m1')})")
                continue
            c = row["core"]
            rd = "/".join(str(x["K"]) for x in row["rounds"])
            ctl = row["controls"]
            log(f"{k} {u['uid'][:60]}: cand {sum(row['n_cand'].values())}, K {rd}, core {c['n']} {c['by_part']} rec {c['rec']} "
                f"in_path {c['in_path']}, rand hit {sum(x['hit'] for x in ctl['random'])}/{a.nrand}, mag hit {ctl['magnitude']['hit']}, "
                f"no_pool hit {ctl['no_pool']['hit']}, "
                f"start rec {row['start']['rec']}, path rec {row['path_part']['rec']} (trace {row['path_part']['trace_rec']}), "
                f"{row['n_forward']} fwds, {row['sec']} s | {row.get('neg_str')}->{row.get('pos_str')}")
    log(f"CORE_DONE {out}")


# ---- self-test ---------------------------------------------------------------------------------------------------------------
def selftest(a):
    sys.path.insert(0, a.code_dir)
    import ab_core as AB
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    AB.patch_gdn()
    torch.manual_seed(0)
    t = AutoConfig.from_pretrained(AB.MODEL, revision=AB.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p_ in model.parameters():
        p_.requires_grad_(False)
    T = CT.Tracer(model, bs=4)
    C = Core(model, bs=4)
    L = C.L
    log(f"self-test model: {L} blocks, kinds {''.join(k[0] for k in C.kinds)}, heads {C.H}, head dims {C.hd}")
    n, w0, w1 = 48, 12, 22
    spans = [[12, 22], [22, 42], [42, 48]]
    unit = None
    for sc, k in ((sc, k) for k in range(40) for sc in (3.0, 30.0, 300.0, 3000.0)):
        if unit is not None:
            break
        r = random.Random(100 + k)
        ids = [r.randrange(5, 1000) for _ in range(n)]
        pool = {l: [[j, r.choice([1, 1, -1])] for j in r.sample(range(128), 6)] for l in range(2, 7)}
        spec = {"pool": pool, "lever": {}, "scale": {l: sc for l in pool}}
        C.set_unit(ids, w0, w1, spans, [0], [1], spec)
        with torch.no_grad():
            C.mode, C.push = "cap", False
            lb = torch.log_softmax(C._run(1).logits[0, -1].float(), -1)
            C.mode, C.push = "cap", True
            lp = torch.log_softmax(C._run(1).logits[0, -1].float(), -1)
            C.mode = None
        tb = int(lb.argmax())
        best = None
        for j in lp.topk(32).indices.tolist():
            if j == tb:
                continue
            mpj, mbj = float(lp[j] - lp[tb]), float(lb[j] - lb[tb])
            if mpj > 0.3 and mbj < -0.3 and (best is None or min(mpj, -mbj) > best[0]):
                best = (min(mpj, -mbj), j)
        if best is not None:
            unit = {"uid": "selftest", "ids": ids, "w0": w0, "w1": w1, "spans": spans, "pos_tok": [best[1]], "neg_tok": [tb],
                    "spec": spec, "seed": 0}
            log(f"self-test unit: scale {sc}, pos {best[1]}, neg {tb}")
            break
    assert unit is not None, "no scale flips the top token"
    C.set_unit(ids, w0, w1, spans, unit["pos_tok"], unit["neg_tok"], unit["spec"])
    m0, m1 = C.capture(False), C.capture(True)
    C.m0, C.m1 = m0, m1
    T.set_unit(ids, w0, w1, spans, unit["pos_tok"], unit["neg_tok"])
    T.set_pool(unit["spec"])
    tb, tp = T.capture(False), T.capture(True)
    d1 = max(abs(m0 - tb["margin"]), abs(m1 - tp["margin"]))
    log(f"margins: core base {m0:.5f} pushed {m1:.5f}; tracer {tb['margin']:.5f} {tp['margin']:.5f}; diff {d1:.2e}")
    assert d1 < 1e-4, "push as activation offset differs from the tracer's push"
    T.set_cf(tb, tp["margin"])
    # part-level equivalence: every component from lmin up is a candidate; part flags -> component keeps
    allc = []
    for l in range(C.lmin, L):
        allc += [(l, 1, h) for h in range(C.H[l])] + [(l, 0, j) for j in range(C.I)]
    C.set_candidates(allc)
    rng = random.Random(3)
    tk, ck, sps = [], [], []
    for q in range(8):
        flags = [[True] * 4 for _ in range(L)]
        for l in range(C.lmin, L):
            for p_ in (0, 1, 3):
                flags[l][p_] = rng.random() < 0.6
            if not flags[l][0]:
                # cptn_trace replaces attn only in the block output (the block's own MLP still reads the kept attention);
                # here the MLP reads the replaced one. The two agree when the block's MLP is replaced as well.
                flags[l][1] = flags[l][3] = False
        sp = [rng.random() < 0.7 for _ in range(3)] if q % 2 else [True] * 3
        k3 = [[[flags[l][p_] and (sp[s] if l >= C.lmin else True) for s in range(3)] for p_ in range(4)] for l in range(L)]
        for l in range(C.lmin):
            k3[l] = [[True] * 3 for _ in range(4)]
        tk.append(k3)
        kc = torch.zeros(C.Nc, dtype=torch.bool)
        for i, (l, g, j) in enumerate(C.comps):
            p_ = int(C.part[i])
            kc[i] = flags[l][0] if p_ == 2 else (flags[l][1] if p_ == 0 else flags[l][3])
        ck.append(kc)
        sps.append(sp)
    mt = [x["margin"] for x in T.evaluate(tk)]
    mc = C.margins(ck, sps)
    d2 = max(abs(x - y) for x, y in zip(mt, mc))
    log(f"part-level equivalence over 8 configs (4 with span masks): max diff {d2:.2e}")
    assert d2 < 1e-4, (mt, mc)
    C.bs = 1
    mc1 = C.margins(ck[:4], sps[:4])
    C.bs = 4
    d3 = max(abs(x - y) for x, y in zip(mc1, mc[:4]))
    log(f"batch 4 vs 1: {d3:.2e}")
    assert d3 < 1e-4
    keep = torch.ones(C.Nc, dtype=torch.bool)
    keep[torch.randperm(C.Nc, generator=torch.Generator().manual_seed(1))[:C.Nc // 3]] = False
    calls = {"n": 0}
    hk = C.layers[C.lmin].mlp.down_proj.register_forward_pre_hook(lambda m_, a_: calls.__setitem__("n", calls["n"] + 1))
    s_ck, mg = C.attribution(keep, ckpt=True, scale=1.0)
    n_ck = calls["n"]
    calls["n"] = 0
    s_no, mg2 = C.attribution(keep, ckpt=False, scale=1.0)
    n_no = calls["n"]
    hk.remove()
    d4 = float((s_ck - s_no).abs().max() / s_no.abs().max().clamp_min(1e-12))
    log(f"attribution with vs without checkpointing: rel diff {d4:.2e}; margin {mg:.5f} vs {mg2:.5f}; "
        f"MLP calls in block {C.lmin}: {n_ck} vs {n_no} (2 vs 1 = recomputed)")
    assert d4 < 1e-4 and n_ck == 2 * n_no, (d4, n_ck, n_no)
    # finite differences on the probe: d margin / d probe matches the gradient
    dt = torch.float32
    C.probe = {key: torch.zeros(C.T, C.dim(*key), dtype=dt, requires_grad=True) for key in C.sel}
    C._set_cfg([keep], [[True] * 3])
    C.mode, C.push = "grad", True
    with torch.enable_grad():
        mm = C._margin(C._run(1).logits)[0]
        mm.backward()
    C.mode = None
    worst = 0.0
    keys = sorted((key for key in C.sel if C.probe[key].grad is not None), key=lambda k_: -float(C.probe[k_].grad.abs().max()))[:6]
    for key in keys:
        G = C.probe[key].grad
        t_, d_ = divmod(int(G.abs().flatten().argmax()), G.shape[1])
        eps = 1e-3
        vals = []
        for sgn in (1, -1):
            with torch.no_grad():
                C.probe[key][t_, d_] = sgn * eps
            C._set_cfg([keep], [[True] * 3])
            C.mode, C.push = "grad", True
            with torch.no_grad():
                vals.append(float(C._margin(C._run(1).logits)[0]))
            C.mode = None
            with torch.no_grad():
                C.probe[key][t_, d_] = 0.0
        fd = (vals[0] - vals[1]) / (2 * eps)
        g_ = float(G[t_, d_])
        worst = max(worst, abs(fd - g_) / max(abs(g_), 1e-9))
        log(f"  fd check {key} t={t_} d={d_}: grad {g_:+.6f} fd {fd:+.6f}")
    C.probe, C.diff, C.km, C.spm = {}, {}, {}, None
    log(f"finite differences vs gradient: worst rel err {worst:.2e}")
    assert worst < 5e-2
    # attribution is first order: one candidate group removed, predicted vs actual
    pred, act = [], []
    s_full, _ = C.attribution(torch.ones(C.Nc, dtype=torch.bool), ckpt=True, scale=1.0)
    mfull = C.margins([torch.ones(C.Nc, dtype=torch.bool)])[0]
    for key, idx in list(C.group.items())[:6]:
        k = torch.ones(C.Nc, dtype=torch.bool)
        k[idx[:4]] = False
        pred.append(-float(s_full[idx[:4]].sum()))
        act.append(C.margins([k])[0] - mfull)
    log("attribution first order (removing 4 components): " + ", ".join(f"{p_:+.4f}/{q_:+.4f}" for p_, q_ in zip(pred, act)))
    # the whole loop on a trace row from cptn_trace
    ns = argparse.Namespace(gap=0.0, smax=3, nrand=3, no_single=True, no_random_pool=True, kcommit=8, cand="all", hold=0.5)
    trow = {"uid": "selftest", "spans": spans, "pool": CT.run_variant(T, unit["spec"], ns, True, 0)}
    assert "path" in trow["pool"], trow["pool"]
    log(f"trace: entry {trow['pool']['entry']}, path nodes {sum(map(sum, trow['pool']['path']))}")
    Rd = Reader(model, {}, threads=4)
    row = run_unit(C, unit, trow, ns, Rd, None)
    assert "core" in row, row
    log(f"core: cand {row['n_cand']}, rounds {[x['K'] for x in row['rounds']]}, core {row['core']}, pruned {row['pruned']}")
    log(f"controls {row['controls']}")
    log(f"spans {row['spans_core']}")
    log(f"start {row['start']}, path_part {row['path_part']}")
    assert row["core"]["margin"] > 0
    keep = torch.zeros(C.Nc, dtype=torch.bool)
    C.set_unit(ids, w0, w1, spans, unit["pos_tok"], unit["neg_tok"], unit["spec"])
    C.m0, C.m1 = C.capture(False), C.capture(True)
    C.set_candidates(C.all_candidates())
    idx = {c: i for i, c in enumerate(C.comps)}
    for e in row["comps"]:
        keep[idx[(e["l"], e["g"], e["j"])]] = True
    mre = C.margins([keep])[0]
    log(f"core re-evaluated from the row's component list: margin {mre:.5f} (row {row['core']['margin']})")
    assert abs(mre - row["core"]["margin"]) < 1e-4
    log(f"first readout entry: {json.dumps(row['comps'][0])[:300]}")
    out = Path(a.out or (HERE / "core_selftest_rows.jsonl"))
    out.write_text(json.dumps(row) + "\n", encoding="utf-8")
    log(f"SELFTEST_OK (wrote {out})")


if __name__ == "__main__":
    main()
