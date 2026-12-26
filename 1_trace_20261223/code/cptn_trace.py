"""Neuron-group path trace (cptn_1223, written 2026-12-23): how the effect of a pushed neuron set reaches a decision, by block, part and token span.

Not the paper's method (Jo et al., NeurIPS 2026). It borrows the tests (a set of parts is kept or replaced together; replacing must
change the decision, keeping must preserve it; smallest sets first; blocks traced from the output down against the path already found)
and changes the nodes, the counterfactual and the decision:

Nodes      (block, part, token span). Parts: attn, mlp:pool (the pushed neurons), mlp:lever (the benchmark's lever pool), mlp:rest.
           The split of the MLP output is exact: the output is linear in the neuron activations, so it is a sum over neuron groups.
           The residual stream is not a node. A replaced part changes only that part's contribution to the block output, so
           "block j needed" asks about block j's computation and not about everything that came up to block j.
Run pair   the same tokens teacher-forced twice. Pushed run = the push added on the window [w0, w1) (it belongs to mlp:pool of the
           pushed layers, as it is an addition to the output of those neurons). Base run = no push. Positions before w0 are identical.
           Replacing a part at positions >= w0 means taking its value from the base run.
Decision   margin = logsumexp(log p[pos_tok]) - logsumexp(log p[neg_tok]) at the last position (the decision token). A unit is traced
           when the pushed run has margin > gap and the base run margin < -gap. "hit" = margin > 0 under a configuration;
           rec = (margin - margin_base) / (margin_pushed - margin_base).
Trace      block j = last ... first, P = path found above j (parts above j outside P are replaced, blocks below j are untouched):
             necessity    all active parts of block j replaced -> the decision must change; if not, block j adds no node (the trace goes on:
                          without res as a node a block that is not needed says nothing about the blocks below)
             sufficiency  a set V of block j kept, the other parts of j replaced -> the decision must hold; smallest sets first, supersets of a
                          set that passed are skipped; the union of the sets that passed joins P (verified once when not itself tested)
Controls   random pool: the same trace with random neurons from the same layers (same counts, sign +1, same push scale); random paths with
           the path's counts per part type; each part type alone; each path block cut alone; every single part replaced alone.
Spans      stage 2, on the found path: path kept in one token span only, path cut in one span only, path cut in one layer band x one span.

Usage (GPU box; ab_core.py as on the boxes, see README):
  AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 python cptn_trace.py UNITS.json.gz OUT.jsonl [--n 20] [--bs 2] [--smax 3]
      [--nrand 3] [--gap 0.5] [--no-single] [--no-random-pool] [--code-dir DIR]
  python cptn_trace.py --selftest [OUT.jsonl]     small random Qwen3.5 model, exact identities and the whole loop (needs torch + transformers)
Unit format: see README.
"""
import argparse
import gzip
import json
import random
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as Fn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cptn_search as S  # noqa: E402

NP = 4
TOL = 0.02


def log(m):
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def norm_spec(spec):
    f = lambda d: {int(k): v for k, v in (d or {}).items()}
    return {"pool": f(spec.get("pool")), "lever": f(spec.get("lever")), "scale": {int(k): float(v) for k, v in spec["scale"].items()}}


class Tracer:
    def __init__(self, model, bs=2, cf_cpu=False):
        self.model, self.bs, self.cf_cpu = model, bs, cf_cpu
        if "gemma" in str(getattr(model.config, "model_type", "")):
            raise SystemExit("Gemma adds its MLP output after a post-feedforward norm: the neuron-group split is written for Qwen3.5 only")
        lm = model.model.language_model if hasattr(model.model, "language_model") else model.model
        self.layers, self.norm, self.head = lm.layers, lm.norm, model.lm_head
        self.L = len(self.layers)
        self.dev = model.get_input_embeddings().weight.device
        self.I = self.layers[0].mlp.down_proj.in_features
        self.mode, self.push_on, self.nfwd = None, False, 0
        self.x, self.a, self.m, self.act = ([None] * self.L for _ in range(4))
        self.kinds = []
        for i, b in enumerate(self.layers):
            lin = getattr(b, "block_type", None) == "linear_attention" or not hasattr(b, "self_attn")
            self.kinds.append("linear" if lin else "full")
            b.register_forward_pre_hook(self._pre(i), with_kwargs=True)
            (b.linear_attn if lin else b.self_attn).register_forward_hook(self._sub(self.a, i))
            b.mlp.register_forward_hook(self._sub(self.m, i))
            b.mlp.down_proj.register_forward_pre_hook(self._actpre(i))
            b.register_forward_hook(self._post(i))

    def _pre(self, i):
        def f(mod, args, kwargs):
            if self.mode is not None:
                self.x[i] = args[0] if args else kwargs["hidden_states"]
        return f

    def _sub(self, store, i):
        def f(mod, args, out):
            if self.mode is not None:
                store[i] = out if torch.is_tensor(out) else out[0]
        return f

    def _actpre(self, i):
        def f(mod, args):
            if self.mode is not None:
                self.act[i] = args[0]
        return f

    def set_unit(self, ids, w0, w1, spans, pos_tok, neg_tok):
        n = len(ids)
        assert 0 < w0 < w1 <= n, (w0, w1, n)
        assert spans[0][0] == w0 and spans[-1][1] == n and all(spans[k][1] == spans[k + 1][0] for k in range(len(spans) - 1)), spans
        self.ids, self.n, self.w0, self.w1, self.spans = list(ids), n, w0, w1, [list(s) for s in spans]
        ps = torch.zeros(n - w0, dtype=torch.long)
        for k, (s, e) in enumerate(spans):
            ps[s - w0:e - w0] = k
        self.posspan = ps.to(self.dev)
        self.S = len(spans)
        self.pos = torch.tensor(list(pos_tok), device=self.dev)
        self.neg = torch.tensor(list(neg_tok), device=self.dev)

    def set_pool(self, spec):
        spec = norm_spec(spec)
        L = self.L
        self.idx = [[None, None] for _ in range(L)]
        self.wsub = [[None, None] for _ in range(L)]
        self.vec = [None] * L
        flags = [[True, False, False, True] for _ in range(L)]
        for l in range(L):
            Wd = self.layers[l].mlp.down_proj.weight
            taken = set()
            for g, key in ((0, "pool"), (1, "lever")):
                js = spec[key].get(l) or []
                if g == 1:
                    js = [j for j in js if (int(j[0]) if isinstance(j, (list, tuple)) else int(j)) not in taken]
                if not js:
                    continue
                jl = [int(j[0]) if isinstance(j, (list, tuple)) else int(j) for j in js]
                if len(set(jl)) != len(jl):
                    raise ValueError(f"layer {l}: the {key} set has a neuron twice")
                if g == 0:
                    taken = set(jl)
                ji = torch.tensor(jl, device=Wd.device)
                self.idx[l][g] = ji
                self.wsub[l][g] = Wd[:, ji]
                flags[l][g + 1] = True
                if g == 0:
                    sg = torch.tensor([float(j[1]) for j in js], device=Wd.device, dtype=Wd.dtype)
                    unit = self.wsub[l][0] / self.wsub[l][0].float().norm(dim=0).clamp_min(1e-6).to(Wd.dtype)
                    self.vec[l] = (unit * sg[None]).sum(1) * float(spec["scale"][l])
        self.flags = flags
        self.active = [[p for p in range(NP) if flags[l][p]] for l in range(L)]

    def _groups(self, i, act, m):
        out = []
        for g in (0, 1):
            if self.idx[i][g] is None:
                out.append(torch.zeros_like(m))
            else:
                out.append(Fn.linear(act[..., self.idx[i][g]], self.wsub[i][g]))
        return out[0], out[1], m - out[0] - out[1]

    def _post(self, i):
        def f(mod, args, out):
            if self.mode is None:
                return None
            o = out if torch.is_tensor(out) else out[0]
            x, a, m, act = self.x[i], self.a[i], self.m[i], self.act[i]
            self.x[i] = self.a[i] = self.m[i] = self.act[i] = None
            mp, ml, mr = self._groups(i, act, m)
            del act, m
            t0 = self.w0
            if self.mode == "cap":
                rec0 = (x + a) + (mp + ml + mr)
                self.cap["err"][i] = float((rec0.float() - o.float()).abs().max() / o.float().abs().max().clamp_min(1e-6))
                if self.push_on and self.vec[i] is not None:
                    mp = mp.clone()
                    mp[:, self.w0:self.w1] += self.vec[i].to(mp.dtype)
                save = (lambda t: t.detach().cpu().clone()) if self.cf_cpu else (lambda t: t.detach().clone())
                self.cap["A"][i] = save(a[0, t0:])
                self.cap["M"][i] = [save(t[0, t0:]) for t in (mp, ml, mr)]
                self.cap["xl"][i] = save(x[0, -1])
                if not (self.push_on and self.vec[i] is not None):
                    return None
                new = (x + a) + (mp + ml + mr)
                return new if torch.is_tensor(out) else (new,) + tuple(out[1:])
            if self.vec[i] is not None:
                mp = mp.clone()
                mp[:, self.w0:self.w1] += self.vec[i].to(mp.dtype)
            kp = self.keep[:, i].to(o.device)
            if bool(kp.all()):
                new = (x + a) + (mp + ml + mr)
            else:
                kpos = kp[:, :, self.posspan.to(o.device)]
                cfp = [self.cf["A"][i]] + list(self.cf["M"][i])
                own = [a, mp, ml, mr]
                parts = []
                for p in range(NP):
                    if bool(kp[:, p].all()):
                        parts.append(own[p])
                        continue
                    cv = cfp[p].to(o.device, own[p].dtype)
                    rep = torch.where(kpos[:, p, :, None], own[p][:, t0:], cv[None])
                    parts.append(torch.cat([own[p][:, :t0], rep], 1))
                new = (x + parts[0]) + (parts[1] + parts[2] + parts[3])
            return new if torch.is_tensor(out) else (new,) + tuple(out[1:])
        return f

    def _margin(self, logits):
        lp = torch.log_softmax(logits[:, -1].float(), -1)
        return torch.logsumexp(lp[:, self.pos.to(lp.device)], -1) - torch.logsumexp(lp[:, self.neg.to(lp.device)], -1)

    @torch.inference_mode()
    def capture(self, push_on):
        L = self.L
        self.cap = {"A": [None] * L, "M": [None] * L, "xl": [None] * L, "err": [0.0] * L}
        self.mode, self.push_on = "cap", push_on
        try:
            o = self.model(input_ids=torch.tensor([self.ids], device=self.dev), use_cache=False, logits_to_keep=1)
        finally:
            self.mode = None
            for k in range(L):
                self.x[k] = self.a[k] = self.m[k] = self.act[k] = None
        cap, self.cap = self.cap, None
        self.nfwd += 1
        cap["margin"] = float(self._margin(o.logits)[0])
        cap["top"] = int(o.logits[0, -1].argmax())
        cap["lp_last"] = torch.log_softmax(o.logits[0, -1].float(), -1).cpu()
        cap["err"] = max(cap["err"])
        return cap

    def set_cf(self, base, m1):
        self.cf = {"A": base["A"], "M": base["M"]}
        self.m0, self.m1 = base["margin"], m1

    @torch.inference_mode()
    def _forward(self, keep):
        B = keep.shape[0]
        self.keep = keep.to(self.dev)
        self.mode, self.push_on = "run", True
        try:
            o = self.model(input_ids=torch.tensor([self.ids] * B, device=self.dev), use_cache=False, logits_to_keep=1)
        finally:
            self.mode = None
            self.keep = None
            for k in range(self.L):
                self.x[k] = self.a[k] = self.m[k] = self.act[k] = None
        self.nfwd += 1
        return self._margin(o.logits).float().cpu()

    def _tensor(self, k):
        t = torch.tensor(k, dtype=torch.bool)
        if t.dim() == 2:
            t = t[:, :, None].expand(-1, -1, self.S)
        return t

    def margins(self, keeps):
        ts = [self._tensor(k) for k in keeps]
        out, i = [], 0
        while i < len(ts):
            chunk = ts[i:i + self.bs]
            try:
                out += self._forward(torch.stack(chunk)).tolist()
            except torch.cuda.OutOfMemoryError:
                if self.bs == 1:
                    raise
                self.bs = max(1, self.bs // 2)
                torch.cuda.empty_cache()
                log(f"out of memory: batch size lowered to {self.bs}")
                continue
            i += len(chunk)
        return out

    def evaluate(self, keeps):
        den = self.m1 - self.m0
        return [{"hit": m > 0, "rec": (m - self.m0) / den, "margin": m} for m in self.margins(keeps)]


def default_spans(w0, w1, n, k):
    if n - k > w1:
        return [[w0, w1], [w1, n - k], [n - k, n]]
    return [[w0, w1], [w1, n]]


def random_spec(T, spec, seed):
    spec = norm_spec(spec)
    rs = {"pool": {}, "lever": spec["lever"], "scale": spec["scale"]}
    for l, js in spec["pool"].items():
        excl = {int(j[0]) for j in js} | {int(j[0]) if isinstance(j, (list, tuple)) else int(j) for j in spec["lever"].get(l, [])}
        rng = random.Random(seed * 1000 + l)
        pick = []
        while len(pick) < len(js):
            j = rng.randrange(T.I)
            if j not in excl and j not in {p[0] for p in pick}:
                pick.append([j, 1])
        rs["pool"][l] = pick
    return rs


def run_variant(T, spec, a, with_spans, seed):
    t0 = time.time()
    n0 = T.nfwd
    T.set_pool(spec)
    base = T.capture(False)
    push = T.capture(True)
    res = {"m0": round(base["margin"], 4), "m1": round(push["margin"], 4), "err": round(max(base["err"], push["err"]), 5)}
    if res["err"] > TOL:
        raise RuntimeError(f"block output differs from the sum of its parts (relative error {res['err']:.3g})")
    if not (push["margin"] > a.gap and base["margin"] < -a.gap):
        res["skip"] = "no_flip"
        return res
    T.set_cf(base, push["margin"])
    del push
    ev = T.evaluate
    path, entry, blocks, repairs = S.trace(ev, T.L, NP, T.active, a.smax)
    if entry >= T.L:
        res["skip"] = "empty_path"
        return res
    ctrl = S.controls(ev, T.L, NP, T.active, path, entry, a.nrand, seed, not a.no_single)
    res.update(path=[[int(v) for v in r] for r in path], entry=entry, blocks=blocks, repairs=repairs, controls=ctrl,
               active=[[int(p) for p in r] for r in T.active])
    if with_spans:
        res["spans"] = S.spans_stage(ev, T.L, NP, T.active, path, entry, T.S)
    res.update(n_forward=T.nfwd - n0, sec=round(time.time() - t0, 1))
    return res


def run_unit(T, u, a):
    ids = [int(x) for x in u["ids"]]
    w0, w1 = int(u["w0"]), int(u["w1"])
    spans = u.get("spans") or default_spans(w0, w1, len(ids), a.kcommit)
    T.set_unit(ids, w0, w1, spans, u["pos_tok"], u["neg_tok"])
    row = {"uid": u["uid"], "n_tok": len(ids), "w0": w0, "w1": w1, "spans": spans, "kinds": "".join(k[0] for k in T.kinds)}
    seed = int(u.get("seed", 0)) + 1223
    row["pool"] = run_variant(T, u["spec"], a, True, seed)
    if not a.no_random_pool and "skip" not in row["pool"]:
        row["random"] = run_variant(T, random_spec(T, u["spec"], seed), a, False, seed)
    return row


def loop(T, units, a):
    out = Path(a.out)
    done, traced = set(), 0
    if out.exists():
        for line in out.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                done.add(r["uid"])
                traced += "skip" not in r["pool"]
    log(f"{len(units)} units in the file, {len(done)} already in {out.name} ({traced} traced); target {a.n} traced; blocks {T.L}")
    with out.open("a", encoding="utf-8") as fh:
        for u in units:
            if traced >= a.n:
                break
            if u["uid"] in done:
                continue
            try:
                row = run_unit(T, u, a)
            except torch.cuda.OutOfMemoryError as e:
                row = {"uid": u["uid"], "error": "out of memory: " + str(e)[:300]}
                torch.cuda.empty_cache()
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if "error" in row:
                log(f"{u['uid']}: {row['error']}")
                continue
            p = row["pool"]
            if "skip" in p:
                log(f"{u['uid']}: {p['skip']} (margin base {p['m0']}, pushed {p['m1']})")
                continue
            traced += 1
            nodes = sum(map(sum, p["path"]))
            log(f"{traced}/{a.n} {u['uid']}: entry block {p['entry']}, {nodes} path nodes, path-only hit {p['controls']['path']['hit']}, "
                f"random pool {row.get('random', {}).get('skip', 'traced' if 'random' in row else 'off')}, {p['n_forward']} forwards, {p['sec']} s")
    log(f"CPTN_DONE {out} traced {traced}")


@torch.inference_mode()
def selftest(a):
    import tempfile
    sys.path.insert(0, a.code_dir)
    import ab_core as C
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    C.patch_gdn()
    torch.manual_seed(0)
    t = AutoConfig.from_pretrained(C.MODEL, revision=C.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers, t.vocab_size = 64, 128, 8, 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    T = Tracer(model, bs=4)
    L = T.L
    log(f"self-test model: {L} blocks, kinds {''.join(k[0] for k in T.kinds)}, {sum(p.numel() for p in model.parameters()) / 1e6:.1f}M parameters")
    n, w0, w1 = 48, 12, 22
    spans = [[12, 22], [22, 42], [42, 48]]

    def unit(k, scale):
        r = random.Random(100 + k)
        ids = [r.randrange(5, 1000) for _ in range(n)]
        pool = {l: [[j, r.choice([1, 1, -1])] for j in r.sample(range(128), 6)] for l in range(2, 7)}
        lever = {}
        for l in range(3, 6):
            ex = {j for j, _ in pool[l]}
            lever[l] = [j for j in r.sample(range(128), 5) if j not in ex]
        return {"uid": f"selftest:{k}", "ids": ids, "w0": w0, "w1": w1, "spans": spans, "seed": k,
                "spec": {"pool": pool, "lever": lever, "scale": {l: scale for l in range(2, 7)}}}

    def flipping(k):
        """A unit whose push not only flips the top token but clears the gap the loop requires, so the selftest runs at the real --gap."""
        for scale in (3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0, 10000.0):
            uk = unit(k, scale)
            T.set_unit(uk["ids"], w0, w1, spans, [0], [1])
            T.set_pool(uk["spec"])
            b, p = T.capture(False), T.capture(True)
            if b["top"] == p["top"]:
                continue
            bt, pt = b["top"], p["top"]
            mp = float(p["lp_last"][pt] - p["lp_last"][bt])
            mb = float(b["lp_last"][pt] - b["lp_last"][bt])
            if mp > a.gap and mb < -a.gap:
                uk["pos_tok"], uk["neg_tok"] = [pt], [bt]
                return uk
            best = None
            for j in p["lp_last"].topk(min(32, p["lp_last"].numel())).indices.tolist():
                if j == bt:
                    continue
                mpj = float(p["lp_last"][j] - p["lp_last"][bt])
                mbj = float(b["lp_last"][j] - b["lp_last"][bt])
                if mpj > a.gap and mbj < -a.gap:
                    sc = min(mpj, -mbj)
                    if best is None or sc > best[0]:
                        best = (sc, j)
            if best is not None:
                uk["pos_tok"], uk["neg_tok"] = [best[1]], [bt]
                return uk
        return None

    u = flipping(0)
    assert u is not None, "no push scale changes the decision of the small model"
    T.set_unit(u["ids"], w0, w1, spans, u["pos_tok"], u["neg_tok"])
    T.set_pool(u["spec"])
    base, push = T.capture(False), T.capture(True)
    assert base["margin"] < 0 < push["margin"], (base["margin"], push["margin"])
    T.set_cf(base, push["margin"])
    d1 = max(base["err"], push["err"])
    ones = [[True] * NP for _ in range(L)]
    zeros = [[(not T.flags[l][p]) for p in range(NP)] for l in range(L)]
    r = T.margins([ones, zeros])
    d2, d3 = abs(r[0] - push["margin"]), abs(r[1] - base["margin"])
    K = [row[:] for row in ones]
    K[L - 1][3] = False
    i = L - 1
    stream = (push["xl"][i] + push["A"][i][-1]) + (push["M"][i][0][-1] + push["M"][i][1][-1] + base["M"][i][2][-1])
    d4 = abs(float(T._margin(T.head(T.norm(stream[None, None])))[0]) - T.margins([K])[0])
    hs = []
    for l in range(L):
        if T.vec[l] is not None:
            def mk(l):
                def hk(mod, args, out):
                    if T.mode is not None:
                        return None
                    o = (out if torch.is_tensor(out) else out[0]).clone()
                    o[:, w0:w1] += T.vec[l].to(o.dtype)
                    return o if torch.is_tensor(out) else (o,) + tuple(out[1:])
                return hk
            hs.append(T.layers[l].register_forward_hook(mk(l)))
    ref = float(T._margin(model(input_ids=torch.tensor([u["ids"]]), use_cache=False, logits_to_keep=1).logits)[0])
    for h in hs:
        h.remove()
    d5 = abs(ref - push["margin"])
    rnd = random.Random(7)
    keeps = [[[[rnd.random() < 0.5 or not T.flags[l][p] for _ in range(T.S)] for p in range(NP)] for l in range(L)] for _ in range(6)]
    T.bs = 4
    m4 = T.margins(keeps)
    T.bs = 1
    m1 = T.margins(keeps)
    T.bs = 4
    d6 = max(abs(x - y) for x, y in zip(m4, m1))
    log(f"identities (max abs difference): block = sum of parts {d1:.2e}, nothing replaced = pushed run {d2:.2e}, everything replaced = base run {d3:.2e}, "
        f"last block's rest replaced = by hand {d4:.2e}, push = added vector at the block output {d5:.2e}, batch 4 vs 1 {d6:.2e}")
    assert max(d1, d2, d3, d4, d5, d6) < 1e-3, "an identity failed"
    units = [x for x in (flipping(k) for k in range(4)) if x is not None]
    assert units, "no synthetic unit flips"
    a.out = a.out or str(Path(tempfile.mkdtemp()) / "selftest_rows.jsonl")
    Path(a.out).unlink(missing_ok=True)
    a.n = max(1, len(units) - 1)
    loop(T, units, a)
    a.n = len(units)
    loop(T, units, a)
    rows = [json.loads(l) for l in open(a.out, encoding="utf-8")]
    assert [r["uid"] for r in rows] == [x["uid"] for x in units], [r["uid"] for r in rows]
    nt = 0
    for row in rows:
        p = row["pool"]
        if "skip" in p:
            continue
        nt += 1
        assert p["controls"]["path"]["hit"], "the path alone must keep the decision"
        assert not p["controls"]["none"]["hit"], "replacing everything from the entry block up must change the decision"
        assert len(p["spans"]["only"]) == len(spans)
    assert nt, "nothing was traced"
    log(f"rows in {a.out}")
    log("SELFTEST_OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--bs", type=int, default=2)
    ap.add_argument("--smax", type=int, default=3)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--gap", type=float, default=0.5)
    ap.add_argument("--kcommit", type=int, default=8)
    ap.add_argument("--no-single", dest="no_single", action="store_true")
    ap.add_argument("--no-random-pool", dest="no_random_pool", action="store_true")
    ap.add_argument("--cf-cpu", dest="cf_cpu", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent / "agentbench2-research" / "code"))
    a = ap.parse_args()
    sys.path.insert(0, a.code_dir)
    if a.selftest:
        a.out = a.units
        return selftest(a)
    if not a.units or not a.out:
        raise SystemExit(__doc__)
    import ab_core as C
    Z = json.load(gzip.open(a.units, "rt", encoding="utf-8"))
    if Z["meta"]["model"] != C.MODEL or Z["meta"]["rev"] != C.REV:
        raise SystemExit(f"the units were built for {Z['meta']['model']} {Z['meta']['rev']}, the model is {C.MODEL} {C.REV}")
    _, model = C.load()
    loop(Tracer(model, bs=a.bs, cf_cpu=a.cf_cpu), Z["units"], a)


if __name__ == "__main__":
    main()
