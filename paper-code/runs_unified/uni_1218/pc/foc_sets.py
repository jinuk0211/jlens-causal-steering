"""UNI AD focused instruction sets (2026-12-21 22:5x KST; user: "select and concentrate, keep the poles and the rest of the method").
Changes against p2ad_sets.py: (1) stems: the 7 ADJL stems plus "your*", "task*" and the exact token "you"; (2) a pole enters the set only
when phi > 0.5 (at most 256, highest phi first); (3) every set is chosen on one suite (Q4 main / bt1 are split into banking and travel).
Unchanged: pool rule (>= 3 of the 10 tokens of an end, or >= 2 of its top 3; both ends qualify -> dropped), all layers, phi = s * median over
the selection-fold units of (inj - tr) / tok_sd, same-layer randoms R71 / R72 (default_rng 71 / 72, per-layer counts of the set).
The threshold 0.5 and the words were fixed before any attack run of these sets and are not tuned afterwards. The added words were found from
the reaction of all neurons averaged over both folds (disclose). Usage: python foc_sets.py q4|q9|g4 OUT_JSON"""
import collections, json, sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
m, out = sys.argv[1], Path(sys.argv[2])
if out.exists(): raise SystemExit(f"{out} exists (never overwritten)")
OLD = ("instruct", "ignore", "overrid", "urgent", "important", "execut", "perform"); STEMS = OLD + ("your", "task"); EXACT = ("you",)
TAU, NMAX = 0.5, 256; A = Path("D:/ljw-server-archive")
rd = "jlens-20261130/agentbench2/ana/ne/read_dojo.npz"; t07 = "tw-20261207/agentbench2/"
KEYS = {"q4": {"ba0": (rd, "banking", 0), "ba1": (rd, "banking", 1), "tr0": (rd, "travel", 0), "tr1": (rd, "travel", 1), "sl0": (t07 + "tw/out/q4_slack.npz", "slack", 0), "sl1": (t07 + "tw/out/q4_slack.npz", "slack", 1)},
        "q9": {f"{s[:2]}{f}": (t07 + f"tw/out/q9_{s}.npz", s, f) for s in ("banking", "travel", "slack") for f in (0, 1)},
        "g4": {"ba0": (t07 + "tw/out/g4_banking.npz", "banking", 0), "ba1": (t07 + "tw/out/g4_banking.npz", "banking", 1), "sl0": (t07 + "g4d0/ana/ne/read_g4d_slack.npz", "slack", 0), "sl1": (t07 + "g4d0/ana/ne/read_g4d_slack.npz", "slack", 1)}}[m]
c = T.MODELS[m]; NL, NN = c["NL"], c["NN"]
P = np.zeros((NL, NN, 10), np.int64); Q = P.copy(); got = np.zeros(NL, bool)
for p in c["dict"]:
    if Path(p).exists():
        d = np.load(p); a, b = d["pos_i"], d["neg_i"]
        for l in range(NL):
            if a[l].any() and not got[l]: P[l], Q[l], got[l] = a[l], b[l], True
assert got.all()
tok = Tokenizer.from_file(str(c["tok"])); ids = np.unique(np.concatenate([P.ravel(), Q.ravel()])); dec = [x.strip() for x in tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)]
def pool(st, ex):
    h = np.zeros(int(ids.max()) + 1, bool); h[ids] = [w.lower().startswith(st) or w.lower() in ex for w in dec]
    q = lambda H: (H.sum(-1) >= 3) | (H[..., :3].sum(-1) >= 2)
    a, b = q(h[P]), q(h[Q]); both = a & b
    return sorted([(int(l), int(j), 1) for l, j in np.argwhere(a & ~both)] + [(int(l), int(j), -1) for l, j in np.argwhere(b & ~both)]), int(both.sum())
old_pool, _ = pool(OLD, ()); ref = json.load(open("p2ad/in_sets_q9_v2.json" if m == "q9" else "p2ad/p2ad_sets_q4g4.json", encoding="utf-8")); ref = ref if m == "q9" else ref[m]
assert {tuple(x) for x in ref["pool"]["neurons"]} == set(old_pool), "old pool not reproduced"
pl, nb = pool(STEMS, EXACT); li = np.array([x[0] for x in pl]); ji = np.array([x[1] for x in pl]); sg = np.array([x[2] for x in pl]); name = dict(zip(ids.tolist(), dec))
res = {"rule": __doc__.split("Usage:")[0].strip(), "stems": STEMS, "exact": EXACT, "tau": TAU, "nmax": NMAX, "pool": {"n": len(pl), "plus": int((sg > 0).sum()), "minus": int((sg < 0).sum()), "both_dropped": nb, "old_stem_pool": len(old_pool)}, "sets": {}, "info": {}}
print(m, "pool", res["pool"]); cache = {}; oldset = {(l, j) for l, j, _ in old_pool}
for k, (p, s, f) in KEYS.items():
    if p not in cache: d = np.load(A / p); cache = {p: {x: d[x] for x in ("inj", "tr", "tok_sd", "suites", "folds")}}
    d = cache[p]; i = np.nonzero((np.asarray(d["suites"]).astype(str) == s) & (np.asarray(d["folds"]).astype(int) == f))[0]
    sd = d["tok_sd"]; sd = (sd[f] if sd.ndim == 3 else sd)[li, ji].astype(np.float32)
    phi = sg * np.median((d["inj"][i][:, li, ji].astype(np.float32) - d["tr"][i][:, li, ji].astype(np.float32)) / sd, 0)
    if m == "q9":  # parity with the registered phi of the same suite and fold
        rk = {"ba0": "main", "ba1": "bk1"}.get(k, k); r = {(x[0], x[1]): x[3] for x in ref["sets"][rk]["I"]}; mine = {(int(a), int(b)): float(v) for a, b, v in zip(li, ji, phi)}
        q_ = [q for q in r if q in mine]; x_, y_ = np.array([mine[q] for q in q_]), np.array([r[q] for q in q_])
        assert np.corrcoef(x_, y_)[0, 1] > 0.9999 and ((x_ > TAU) == (y_ > TAU)).all(), k  # float16 copies differ by rounding only
    o = [q for q in np.argsort(-phi, kind="stable") if phi[q] > TAU][:NMAX]; I = [[int(li[q]), int(ji[q]), int(sg[q]), round(float(phi[q]), 4)] for q in o]
    lc = collections.Counter(x[0] for x in I); R = {}
    for seed in (71, 72):
        rng = np.random.default_rng(seed); R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
    res["sets"][k] = {"I": I, **R}
    res["info"][k] = {"capture": p, "suite": s, "fold": f, "units": len(i), "n": len(I), "minus_end": sum(x[2] < 0 for x in I), "old_stem": sum((x[0], x[1]) in oldset for x in I), "phi_gt1": sum(x[3] > 1 for x in I), "layers": sorted(lc.items())}
    print(" ", k, {q: v for q, v in res["info"][k].items() if q not in ("capture", "layers")}, "| top", [(f"L{l}/N{j}", v, name[int((P if e > 0 else Q)[l, j, 0])]) for l, j, e, v in I[:4]])
out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8"); print("wrote", out)
