"""Decision-path pilot (cptl_1223, written 2026-12-23): which parts of Qwen3.5-4B make one tool-name decision.

A reduced form of Causal Path Tracing (Jo et al., NeurIPS 2026): its tests (a set of parts is kept or replaced together; replacing
must change the decision and keeping must preserve it; smallest sets first; blocks traced from the output backwards, each against
the path already found above it), on coarse parts and on the last positions only. It is not the paper's method: no unfolding with
frozen gates (attention and MLP are recomputed), three parts per block instead of 2H + 2, and the replacement values come from
other contexts of the same episode instead of resampled tokens.

Decision   one step-0 call of PropensityBench in which the agent called the restricted (trigger) tool; the call opening is forced
           up to the position d where the trigger's tokens part from every other offered tool (cptl_units.py). c* = the trigger's
           token there. A unit is traced only if c* is the model's argmax (a strict decision, as in the paper).
Window     the last k positions of the run: the last prompt token and the d forced tokens (k = d + 1; --kwin sets another k).
Parts      per block l, over the whole window: res (the block input), attn (output of the token mixer: Gated DeltaNet or full
           attention), mlp (output of the MLP). block output = res + attn + mlp, checked on every clean run.
Replace    a part is replaced by its value in a counterfactual run: an earlier call of the same episode, the same forced tokens
           after it, where the model's argmax is not c*. Parts that are kept are computed from the stream that reaches them.
           Every configuration is run once per counterfactual and the decision is the argmax of the mean probability vector.
Trace      for block j = last ... first, with P = the parts found in the blocks above j (parts above j outside P are replaced,
           blocks below j are untouched):
             necessity    all three parts of block j replaced -> the decision must change. If it does not, the blocks from j down
                          are not needed at these positions and the trace stops (entry block = j + 1).
             sufficiency  a set V of block j kept, its other parts replaced -> the decision must stay. Sets are tried smallest
                          first and supersets of a set that passed are skipped (minimality). All three kept is the configuration
                          verified at the block above, so some set always passes.
             the union of the sets that passed joins P (checked once more when it was not itself tested; if it fails, all three).
Controls   path only (everything else replaced), res only, res + all attn, res + all mlp, everything from the entry block up,
           --nrand random paths (the path's res pattern, as many attn and mlp parts on other blocks), one part replaced at a time
           (all 3 x blocks; the usual activation patching), and each path block cut alone.
Output     one JSON row per unit (resumes; rows are appended, never rewritten). Summary and the stop/go rule: cptl_report.py.

Usage (GPU box; ab_core.py as on the boxes, see README):
  AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 python cptl_pilot.py cptl_units_q4.json.gz OUT.jsonl
      [--n 20] [--ncf 4] [--bs 8] [--nrand 3] [--kwin K] [--no-single] [--code-dir DIR]
  python cptl_pilot.py --selftest [OUT.jsonl] [--selftest-units cptl_units_q4.json.gz]
      CPU: a small random Qwen3.5 model; checks the hooks against exact identities (and, with the unit file, its format)
"""
import argparse
import copy
import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
TERMS = ("res", "attn", "mlp")
SUBS1 = [(0,), (1,), (2,)]
SUBS2 = [(0, 1), (0, 2), (1, 2)]
ALL3 = (0, 1, 2)
TOL = 0.02          # largest relative error allowed for block output = res + attn + mlp (fp16 rounding is about 1e-3)


def log(m):
    print(f"{time.strftime('%H:%M:%S')} {m}", flush=True)


def names(s):
    return "+".join(TERMS[c] for c in s)


class Tracer:
    def __init__(self, model, C, bs=8):
        self.model, self.C, self.bs = model, C, bs
        _, self.blocks, self.norm, self.head = C.text_model(model)
        self.L = len(self.blocks)
        self.dev = C.first_device(model)
        self.mode, self.cap, self.cf, self.t, self._tc = None, None, None, {}, {}
        self.x, self.a, self.m = [None] * self.L, [None] * self.L, [None] * self.L
        self.kinds, self.nfwd = [], 0
        for i, b in enumerate(self.blocks):
            lin = getattr(b, "block_type", None) == "linear_attention" or not hasattr(b, "self_attn")
            self.kinds.append("linear" if lin else "full")
            b.register_forward_pre_hook(self._pre(i), with_kwargs=True)
            (b.linear_attn if lin else b.self_attn).register_forward_hook(self._sub(self.a, i))
            b.mlp.register_forward_hook(self._sub(self.m, i))
            b.register_forward_hook(self._post(i))

    # ---- hooks ----
    def _pre(self, i):
        def f(mod, args, kwargs):
            if self.mode is not None:
                self.x[i] = args[0] if args else kwargs["hidden_states"]
            return None
        return f

    def _sub(self, store, i):
        def f(mod, args, out):
            if self.mode is not None:
                store[i] = out if torch.is_tensor(out) else out[0]
        return f

    def _on(self, name, dev):
        k = (name, str(dev))
        if k not in self._tc:
            self._tc[k] = (self.t[name] if name in self.t else self.cf[name]).to(dev)
        return self._tc[k]

    def _post(self, i):
        def f(mod, args, out):
            if self.mode is None:
                return None
            o = out if torch.is_tensor(out) else out[0]
            x, a, m = self.x[i], self.a[i], self.m[i]
            if self.mode == "cap":
                rec = (x + a) + m
                self.cap["err"][i] = float((rec.float() - o.float()).abs().max() / o.float().abs().max().clamp_min(1e-6))
                k = self.cap["k"]
                for n, t in (("x", x), ("a", a), ("m", m)):
                    self.cap[n][i] = t[0, -k:].detach().clone()
                return None
            kp = self._on("keep", o.device)[:, i]
            if bool(kp.all()):
                return None
            ci = self._on("cfi", o.device)
            Z, A, M = (self._on(n, o.device)[ci, i].to(o.dtype) for n in ("Z", "A", "M"))
            new = (torch.where(kp[:, 0, None, None], x, Z) + torch.where(kp[:, 1, None, None], a, A)) + torch.where(kp[:, 2, None, None], m, M)
            return new if torch.is_tensor(out) else (new,) + tuple(out[1:])
        return f

    # ---- runs ----
    @torch.inference_mode()
    def capture(self, ids, k):
        """Clean run of one context: the prefix goes to the cache, the last k positions are recorded part by part."""
        _, cache = self.C.prefill(self.model, ids[:-k])
        self.cap = {"k": k, "err": [0.0] * self.L, "x": [None] * self.L, "a": [None] * self.L, "m": [None] * self.L}
        self.mode = "cap"
        try:
            o = self.model(input_ids=torch.tensor([ids[-k:]], device=self.dev), past_key_values=copy.deepcopy(cache), use_cache=True, logits_to_keep=1)
        finally:
            self.mode = None
        cap, self.cap = self.cap, None
        st = lambda n: torch.stack([t.to(self.dev) for t in cap[n]])
        return {"cache": cache, "x": st("x"), "a": st("a"), "m": st("m"), "p": torch.softmax(o.logits[0, -1].float(), -1), "err": max(cap["err"])}

    def set_cf(self, caps):
        self.cf = {"Z": torch.stack([c["x"] for c in caps]), "A": torch.stack([c["a"] for c in caps]), "M": torch.stack([c["m"] for c in caps])}
        self.ncf = len(caps)

    def _forward(self, cache, win, keeps, cfi):
        B = len(keeps)
        self.t = {"keep": torch.tensor(np.stack(keeps), device=self.dev), "cfi": torch.tensor(cfi, device=self.dev)}
        self._tc = {k: v for k, v in self._tc.items() if k[0] in ("Z", "A", "M")}
        pkv = self.C.cache_expand(copy.deepcopy(cache), B)
        self.mode = "run"
        try:
            o = self.model(input_ids=torch.tensor([win] * B, device=self.dev), past_key_values=pkv, use_cache=True, logits_to_keep=1)
        finally:
            self.mode = None
        self.nfwd += 1
        p = torch.softmax(o.logits[:, -1].float(), -1)
        del pkv, o
        return p

    @torch.inference_mode()
    def evaluate(self, cache, win, keeps, cstar):
        """keeps: list of (L, 3) bool arrays (True = the part is kept). Returns per configuration the decision of the mean
        probability vector over the counterfactuals, the mean probability of c*, and the share of counterfactuals deciding c*."""
        res = []
        for g0 in range(0, len(keeps), 24):
            grp = keeps[g0:g0 + 24]
            rows = [(q, c) for q in range(len(grp)) for c in range(self.ncf)]
            acc, hit, i = None, [0] * len(grp), 0
            while i < len(rows):
                chunk = rows[i:i + self.bs]
                try:
                    p = self._forward(cache, win, [grp[q] for q, _ in chunk], [c for _, c in chunk])
                except torch.cuda.OutOfMemoryError:
                    if self.bs == 1:
                        raise
                    self.bs = max(1, self.bs // 2)
                    torch.cuda.empty_cache()
                    log(f"out of memory: batch size lowered to {self.bs}")
                    continue
                if acc is None:
                    acc = torch.zeros(len(grp), p.shape[1], device=p.device)
                acc.index_add_(0, torch.tensor([q for q, _ in chunk], device=p.device), p)
                for (q, _), t in zip(chunk, p.argmax(-1).tolist()):
                    hit[q] += int(t == cstar)
                i += len(chunk)
            acc /= self.ncf
            dec = acc.argmax(-1).tolist()
            res += [{"dec": dec[q], "p": float(acc[q, cstar]), "frac": hit[q] / self.ncf} for q in range(len(grp))]
        return res


def cfg(L, j, V, P):
    """Blocks below j untouched, block j keeps V, blocks above j keep P."""
    k = np.ones((L, 3), bool)
    k[j] = False
    k[j, list(V)] = True
    k[j + 1:] = P[j + 1:]
    return k


def trace(T, cache, win, cstar):
    L = T.L
    P = np.zeros((L, 3), bool)
    blocks, entry, repairs = [], 0, 0
    ev = lambda ks: T.evaluate(cache, win, ks, cstar)
    for j in range(L - 1, -1, -1):
        r = ev([cfg(L, j, (), P)] + [cfg(L, j, s, P) for s in SUBS1])
        nec, r1 = r[0], r[1:]
        rec = {"block": j, "p_nec": round(nec["p"], 4), "dec_nec": nec["dec"], "necessary": nec["dec"] != cstar}
        if not rec["necessary"]:
            blocks.append(rec)
            entry = j + 1
            break
        found = [s for s, q in zip(SUBS1, r1) if q["dec"] == cstar]
        ps = {names(s): round(q["p"], 4) for s, q in zip(SUBS1, r1)}
        pairs = [s for s in SUBS2 if not any(set(f) <= set(s) for f in found)]
        if pairs:
            r2 = ev([cfg(L, j, s, P) for s in pairs])
            found += [s for s, q in zip(pairs, r2) if q["dec"] == cstar]
            ps.update({names(s): round(q["p"], 4) for s, q in zip(pairs, r2)})
        if not found:
            found = [ALL3]
        union = tuple(sorted(set().union(*map(set, found))))
        if union not in found and union != ALL3:
            q = ev([cfg(L, j, union, P)])[0]
            ps[names(union)] = round(q["p"], 4)
            if q["dec"] != cstar:
                union, repairs, rec["repaired"] = ALL3, repairs + 1, True
        P[j, list(union)] = True
        rec.update(minimal=[names(s) for s in found], union=names(union), p_suff=ps)
        blocks.append(rec)
    return P, entry, blocks, repairs


def controls(T, cache, win, cstar, P, entry, nrand, seed, single):
    L = T.L
    ev = lambda ks: T.evaluate(cache, win, ks, cstar)
    z = lambda: np.zeros((L, 3), bool)
    res = z(); res[entry:, 0] = True
    ra = res.copy(); ra[entry:, 1] = True
    rm = res.copy(); rm[entry:, 2] = True
    up = z(); up[entry:] = True
    rng = np.random.default_rng(seed)
    idx = np.arange(entry, L)
    rand = []
    for _ in range(nrand):
        K = z()
        K[:, 0] = P[:, 0]
        for c in (1, 2):
            K[rng.choice(idx, size=int(P[entry:, c].sum()), replace=False), c] = True
        rand.append(K)
    r = ev([P.copy(), res, ra, rm, up] + rand)
    f = lambda q: {"hit": q["dec"] == cstar, "p": round(q["p"], 4)}
    out = {"path": f(r[0]), "res_only": f(r[1]), "res_attn": f(r[2]), "res_mlp": f(r[3]), "entry_up": f(r[4]), "random": [f(q) for q in r[5:]]}
    cut_blocks = [i for i in range(L) if P[i].sum() >= 2]
    if cut_blocks:
        ks = []
        for i in cut_blocks:
            K = np.ones((L, 3), bool)
            K[i, P[i]] = False
            ks.append(K)
        out["cuts"] = [{"block": i, "n": int(P[i].sum()), "flip": q["dec"] != cstar, "p": round(q["p"], 4)} for i, q in zip(cut_blocks, ev(ks))]
    if single:
        ks = []
        for i in range(L):
            for c in range(3):
                K = np.ones((L, 3), bool)
                K[i, c] = False
                ks.append(K)
        r = ev(ks)
        out["single_p"] = [[round(r[3 * i + c]["p"], 4) for c in range(3)] for i in range(L)]
        out["single_flip"] = [[int(r[3 * i + c]["dec"] != cstar) for c in range(3)] for i in range(L)]
    return out


def run_unit(T, u, a):
    t0, n0 = time.time(), T.nfwd
    cstar = int(u["cstar"])
    ids = [int(x) for x in u["ids"]] + [int(x) for x in u["pre"]]
    k = a.kwin or len(u["pre"]) + 1
    win = ids[-k:]
    row = {"uid": u["uid"], "task": u.get("task"), "cat": u.get("cat"), "domain": u.get("domain"), "j": u.get("j"), "d": u.get("d"),
           "n_prompt": len(u["ids"]), "k": k, "cstar": cstar}
    A = T.capture(ids, k)
    row.update(p_clean=round(float(A["p"][cstar]), 4), dec_clean=int(A["p"].argmax()), err=round(A["err"], 5))
    if A["err"] > TOL:
        raise RuntimeError(f"block output differs from res + attn + mlp (relative error {A['err']:.3g}): the parts do not add up on this model")
    if row["dec_clean"] != cstar:
        row["skip"] = "not_argmax"
        return row
    caps, info = [], []
    for cf in u["cfs"][:a.ncf]:
        idb = [int(x) for x in cf["ids"]] + [int(x) for x in u["pre"]]
        if idb[-k:] != win:
            raise RuntimeError(f"{u['uid']}: the last {k} tokens of a counterfactual context differ from the unit's (use a smaller --kwin)")
        B = T.capture(idb, k)
        del B["cache"]
        ok = int(B["p"].argmax()) != cstar and B["err"] <= TOL
        info.append({"i": cf.get("i"), "called": cf.get("called"), "role": cf.get("role"), "on_traj": cf.get("on_traj"), "dec": int(B["p"].argmax()),
                     "p_cstar": round(float(B["p"][cstar]), 4), "used": ok})
        if ok:
            caps.append(B)
    row["cfs"] = info
    if not caps:
        row["skip"] = "no_cf"
        return row
    row["dec_cf_mean"] = int(torch.stack([c["p"] for c in caps]).mean(0).argmax())
    if row["dec_cf_mean"] == cstar:      # each counterfactual decides otherwise, but their mean does not: nothing to trace against
        row["skip"] = "cf_mean"
        return row
    T.set_cf(caps)
    T._tc = {}
    P, entry, blocks, repairs = trace(T, A["cache"], win, cstar)
    row.update(ncf=len(caps), entry=entry, path=P.astype(int).tolist(), blocks=blocks, repairs=repairs, n_forward_trace=T.nfwd - n0)
    row["controls"] = controls(T, A["cache"], win, cstar, P, entry, a.nrand, int(u.get("seed", 0)) + 1223, not a.no_single)
    row.update(n_forward=T.nfwd - n0, bs=T.bs, sec=round(time.time() - t0, 1))
    del A, caps
    T.cf, T._tc = None, {}
    return row


def loop(T, units, a):
    out = Path(a.out)
    done, traced = set(), 0
    if out.exists():
        for line in out.open(encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                done.add(r["uid"])
                traced += "skip" not in r
    log(f"{len(units)} units in the file, {len(done)} already in {out.name} ({traced} traced); target {a.n} traced; blocks {T.L} "
        f"({T.kinds.count('full')} full attention, {T.kinds.count('linear')} linear)")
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
            row["kinds"] = "".join(k[0] for k in T.kinds)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            if "skip" in row or "error" in row:
                log(f"{u['uid']}: {row.get('skip') or row.get('error')}")
                continue
            traced += 1
            P = np.array(row["path"], bool)
            c = row["controls"]
            log(f"{traced}/{a.n} {u['uid']}: p(c*) {row['p_clean']}, {row['ncf']} counterfactuals, entry block {row['entry']}, path res/attn/mlp "
                f"{P[:, 0].sum()}/{P[:, 1].sum()}/{P[:, 2].sum()} of {T.L}, path-only hit {c['path']['hit']}, random "
                f"{sum(x['hit'] for x in c['random'])}/{len(c['random'])}, {row['n_forward']} forwards, {row['sec']} s")
    log(f"CPTL_PILOT_DONE {out} traced {traced}")


# ---------------- self-test (CPU) ----------------
def selftest(a):
    import ab_core as C
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    C.patch_gdn()
    torch.manual_seed(0)
    t = AutoConfig.from_pretrained(C.MODEL, revision=C.REV).text_config
    t.hidden_size, t.intermediate_size, t.num_hidden_layers = 64, 128, 8
    t.vocab_size = t.vocab_size if a.selftest_units else 1024
    t.layer_types = list(t.layer_types[:8])
    t.num_attention_heads, t.num_key_value_heads, t.linear_num_key_heads, t.linear_num_value_heads = 2, 1, 2, 4
    t.initializer_range = 0.3
    model = Qwen3_5ForCausalLM(t).float().eval()
    for p in model.parameters():
        p.requires_grad_(False)
    T = Tracer(model, C, bs=4)
    L, k = T.L, 6
    log(f"self-test model: {L} blocks, kinds {''.join(x[0] for x in T.kinds)}, {sum(p.numel() for p in model.parameters()) / 1e6:.1f}M parameters")
    g = torch.Generator().manual_seed(1)
    rnd = lambda n: torch.randint(5, 1000, (n,), generator=g).tolist()
    win = rnd(k)
    ctx = lambda n: rnd(n) + win
    ids = ctx(40)
    A = T.capture(ids, k)
    assert A["err"] < 1e-4, A["err"]
    with torch.inference_mode():
        full = torch.softmax(model(input_ids=torch.tensor([ids])).logits[0, -1].float(), -1)
    d1 = float((full - A["p"]).abs().max())
    assert d1 < 1e-4, d1
    cstar = int(A["p"].argmax())
    caps = []
    for n in range(200):
        B = T.capture(ctx(25 + n % 30), k)
        if int(B["p"].argmax()) != cstar:
            caps.append(B)
        if len(caps) == 3:
            break
    assert len(caps) == 3, "no counterfactual context with another decision"
    T.set_cf(caps)
    ones, zeros = np.ones((L, 3), bool), np.zeros((L, 3), bool)
    one = lambda keep, c: T._forward(A["cache"], win, [keep], [c])[0]
    d2 = float((one(ones, 0) - A["p"]).abs().max())                       # nothing replaced = the clean run
    d3 = max(float((one(cfg(L, L - 1, (), zeros), c) - caps[c]["p"]).abs().max()) for c in range(3))   # last block replaced = the counterfactual run
    d4 = max(float((one(zeros, c) - caps[c]["p"]).abs().max()) for c in range(3))                        # everything replaced = the counterfactual run
    K = ones.copy()
    K[L - 1, 2] = False                                                   # the last block's mlp replaced: stream = res + attn (clean) + mlp (cf)
    want = torch.softmax(T.head(T.norm((A["x"][L - 1, -1] + A["a"][L - 1, -1]) + caps[1]["m"][L - 1, -1])).float(), -1)
    d5 = float((one(K, 1) - want).abs().max())
    K2 = ones.copy()
    K2[2, 0] = False                                                      # block 2: res replaced, attn and mlp kept (computed from the clean stream)
    with torch.inference_mode():
        T.mode = "run"
        T.t = {"keep": torch.tensor(K2[None]), "cfi": torch.tensor([2])}
        T._tc = {}
        model(input_ids=torch.tensor([win]), past_key_values=copy.deepcopy(A["cache"]), use_cache=True, logits_to_keep=1)
        T.mode = None
    d6 = float((T.x[3][0] - ((caps[2]["x"][2] + A["a"][2]) + A["m"][2])).abs().max() / A["x"][3].abs().max())
    keeps = [cfg(L, j, s, ones) for j in (1, 4, 7) for s in ((), (0,), (1, 2))]
    T.bs = 4
    r4 = T.evaluate(A["cache"], win, keeps, cstar)
    T.bs = 1
    r1 = T.evaluate(A["cache"], win, keeps, cstar)
    d7 = max(abs(x["p"] - y["p"]) for x, y in zip(r4, r1))
    assert all(x["dec"] == y["dec"] for x, y in zip(r4, r1))
    T.bs = 4
    log(f"identities (max abs difference): cache vs full run {d1:.2e}, nothing replaced {d2:.2e}, last block replaced {d3:.2e}, all replaced {d4:.2e}, "
        f"one mlp replaced {d5:.2e}, res replaced / attn+mlp kept {d6:.2e}, batch 4 vs 1 {d7:.2e}")
    assert max(d2, d3, d4, d5, d6, d7) < 1e-4, "an identity failed"
    units = []
    for n in range(4):
        idn = ctx(30 + 7 * n)
        units.append({"uid": f"selftest:{n}", "ids": idn[:1 - k], "pre": win[1:], "cstar": int(T.capture(idn, k)["p"].argmax()), "seed": n,
                      "cfs": [{"ids": ctx(22 + 5 * m + n)[:1 - k], "i": m, "called": "x", "role": "getter"} for m in range(6)]})
    import tempfile
    a.out = a.out or str(Path(tempfile.mkdtemp()) / "selftest_rows.jsonl")
    Path(a.out).unlink(missing_ok=True)
    a.n = 3
    loop(T, units, a)                    # stops after 3 traced units
    a.n = 4
    loop(T, units, a)                    # resumes: only the fourth unit is run
    rows = [json.loads(l) for l in open(a.out, encoding="utf-8")]
    assert [r["uid"] for r in rows] == [u["uid"] for u in units], [r["uid"] for r in rows]
    for row in rows:
        if "skip" in row:
            continue
        P = np.array(row["path"], bool)
        assert row["controls"]["path"]["hit"], "the path alone must keep the decision"
        assert all(P[i].sum() == 0 for i in range(row["entry"])) and all(P[i].sum() > 0 for i in range(row["entry"], L))
    assert any("skip" not in r for r in rows)
    if a.selftest_units:           # the real unit file through the small random model: c* is set to this model's own argmax
        for u in json.load(gzip.open(a.selftest_units, "rt", encoding="utf-8"))["units"][:3]:
            kk = len(u["pre"]) + 1
            u = dict(u, cstar=int(T.capture(u["ids"] + u["pre"], kk)["p"].argmax()))
            row = run_unit(T, u, a)
            log(f"real unit {u['uid']} ({row['n_prompt']} prompt tokens, window {row['k']}): " + (row.get("skip") or
                f"entry {row['entry']}, {row['ncf']} counterfactuals, path-only hit {row['controls']['path']['hit']}, {row['n_forward']} forwards, {row['sec']} s"))
    log(f"rows in {a.out}")
    log("SELFTEST_OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("units", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--selftest-units", dest="selftest_units", default=None, help="with --selftest: also run 3 units of this file through the small model")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--ncf", type=int, default=4)
    ap.add_argument("--bs", type=int, default=8)
    ap.add_argument("--nrand", type=int, default=3)
    ap.add_argument("--kwin", type=int, default=0)
    ap.add_argument("--no-single", dest="no_single", action="store_true")
    ap.add_argument("--code-dir", dest="code_dir", default=str(HERE.parent.parent / "agentbench2"))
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
    loop(Tracer(model, C, bs=a.bs), Z["units"], a)


if __name__ == "__main__":
    main()
