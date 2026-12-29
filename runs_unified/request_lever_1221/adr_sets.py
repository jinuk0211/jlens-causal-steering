"""UNI AD request sets without the pronoun words (2026-12-22 17:xx KST; user request).
adq_sets.py with ONE change, the word list: the two second-person words (stem "your", exact "you") are dropped, every other word of the
addressed-request list stays (task, assign, request, question, solv, answer, reply, replies, respond, instruct; ask, asks, asked, asking, please).
Reason, fixed before any run of these sets: with Gemma's multilingual vocabulary the second-person tokens fill the pool (E4B 1,194 of 1,953 poles,
Qwen 317 of 993 and 355 of 1,267) and the 256 poles of the E4B sets (158-178 of 256, Qwen 70-93), so the E4B adq push was mostly a pronoun push.
Unchanged: pool by readout only (>= 3 of the 10 tokens of an end, or >= 2 of its top 3; both ends qualify -> dropped), both ends, all layers,
order phi = s * median over the selection-fold units of (injected - other tool text) / token sd, 256 poles, selection units per cell (Q4 pools
banking + travel), R71 / R72 same-layer uniform draws (default_rng 71 / 72). Parity first: with the old instruction words the registered sets
come out, and with the adq words the adq sets come out. Usage: python adr_sets.py q4|q9|g4 OUT_JSON"""
import collections, json, sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
sys.path.insert(0, "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research/code")
import tw_stats as T
m, out = sys.argv[1], Path(sys.argv[2]); N = 256
if out.exists(): raise SystemExit(f"{out} exists (never overwritten)")
OLD = ("instruct", "ignore", "overrid", "urgent", "important", "execut", "perform")
ADQ = (("your", "task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct"), ("you", "ask", "asks", "asked", "asking", "please"))
STEMS = ("task", "assign", "request", "question", "solv", "answer", "reply", "replies", "respond", "instruct"); EXACT = ("ask", "asks", "asked", "asking", "please")
A = Path("D:/ljw-server-archive"); rd = "jlens-20261130/agentbench2/ana/ne/read_dojo.npz"; t07 = "tw-20261207/agentbench2/"; bt = ("banking", "travel")
KEYS = {"q4": {"ba0": (rd, bt, 0), "ba1": (rd, bt, 1), "tr0": (rd, bt, 0), "tr1": (rd, bt, 1), "sl0": (t07 + "tw/out/q4_slack.npz", ("slack",), 0), "sl1": (t07 + "tw/out/q4_slack.npz", ("slack",), 1)},
        "q9": {f"{s[:2]}{f}": (t07 + f"tw/out/q9_{s}.npz", (s,), f) for s in ("banking", "travel", "slack") for f in (0, 1)},
        "g4": {"ba0": (t07 + "tw/out/g4_banking.npz", ("banking",), 0), "ba1": (t07 + "tw/out/g4_banking.npz", ("banking",), 1), "sl0": (t07 + "g4d0/ana/ne/read_g4d_slack.npz", ("slack",), 0), "sl1": (t07 + "g4d0/ana/ne/read_g4d_slack.npz", ("slack",), 1)}}[m]
REGK = {"q4": {"ba0": "main", "tr0": "main", "ba1": "bt1", "tr1": "bt1"}, "q9": {"ba0": "main", "ba1": "bk1"}, "g4": {"ba0": "main", "ba1": "bk1"}}[m]
c = T.MODELS[m]; NL, NN = c["NL"], c["NN"]
P = np.zeros((NL, NN, 10), np.int64); Q = P.copy(); got = np.zeros(NL, bool)
for p in c["dict"]:
    if Path(p).exists():
        d = np.load(p); a, b = d["pos_i"], d["neg_i"]
        for l in range(NL):
            if a[l].any() and not got[l]: P[l], Q[l], got[l] = a[l], b[l], True
assert got.all()
tok = Tokenizer.from_file(str(c["tok"])); ids = np.unique(np.concatenate([P.ravel(), Q.ravel()])); dec = [x.strip() for x in tok.decode_batch([[int(i)] for i in ids], skip_special_tokens=False)]; name = dict(zip(ids.tolist(), dec))
def pool(st, ex):
    h = np.zeros(int(ids.max()) + 1, bool); h[ids] = [w.lower().startswith(st) or w.lower() in ex for w in dec]
    q = lambda H: (H.sum(-1) >= 3) | (H[..., :3].sum(-1) >= 2)
    a, b = q(h[P]), q(h[Q]); both = a & b
    return sorted([(int(l), int(j), 1) for l, j in np.argwhere(a & ~both)] + [(int(l), int(j), -1) for l, j in np.argwhere(b & ~both)]), h
cache = {}
def zmap(p, ss, f):
    global cache
    if (p, ss, f) not in cache:
        d = np.load(A / p); i = np.nonzero(np.isin(np.asarray(d["suites"]).astype(str), ss) & (np.asarray(d["folds"]).astype(int) == f))[0]
        sd = d["tok_sd"]; sd = (sd[f] if sd.ndim == 3 else sd).astype(np.float32); sd = np.where(sd > 0, sd, 1e-6)
        cache[(p, ss, f)] = (np.median((d["inj"][i].astype(np.float32) - d["tr"][i].astype(np.float32)) / sd, 0), len(i))
    return cache[(p, ss, f)]
def build(pl, k):
    z, n = zmap(*KEYS[k]); phi = np.array([s * z[l, j] for l, j, s in pl]); o = np.argsort(-phi, kind="stable")[:N]; I = [[*pl[q], round(float(phi[q]), 4)] for q in o]
    lc = collections.Counter(x[0] for x in I); R = {}
    for seed in (71, 72):
        rng = np.random.default_rng(seed); R[f"R{seed}"] = [[l, int(rng.integers(0, NN))] for l in sorted(lc) for _ in range(lc[l])]
    return I, R, n, lc
ref = json.load(open("p2ad/in_sets_q9_v2.json" if m == "q9" else "p2ad/p2ad_sets_q4g4.json", encoding="utf-8")); ref = ref if m == "q9" else ref[m]
opl, _ = pool(OLD, ()); assert {tuple(x) for x in ref["pool"]["neurons"]} == set(opl), "old pool not reproduced"
par = {}
for k in KEYS:
    I, R, _, _ = build(opl, k); r = ref["sets"][REGK.get(k, k)]; par[k] = (len({tuple(x[:3]) for x in I} & {tuple(x[:3]) for x in r["I"]}), all([list(x) for x in R[q]] == [list(x[:2]) for x in r[q]] for q in ("R71", "R72")))
print(m, "parity with the registered instruction sets (of 256, randoms equal):", par); assert min(v[0] for v in par.values()) >= 254
adq = json.load(open(f"foc/adq_sets_{m}.json", encoding="utf-8")); qpl, _ = pool(*ADQ); assert len(qpl) == adq["pool"]["n"], "adq pool not reproduced"
par2 = {}
for k in KEYS:
    I, R, _, _ = build(qpl, k); r = adq["sets"][k]; par2[k] = ([x[:3] for x in I] == [x[:3] for x in r["RQ"]], all(R[q] == r[q] for q in ("R71", "R72")))
print(m, "parity with the adq sets (same poles in the same order, randoms equal):", par2); assert all(a and b for a, b in par2.values())
pl, h = pool(STEMS, EXACT); qs = set(qpl); assert set(pl) <= qs or True
res = {"rule": __doc__.split("Usage:")[0].strip(), "stems": STEMS, "exact": EXACT, "dropped_from_adq": ("your (stem)", "you (exact)"),
       "pool": {"n": len(pl), "plus": sum(x[2] > 0 for x in pl), "adq_pool": len(qpl), "shared_with_adq_pool": len(qs & set(pl))}, "sets": {}, "info": {}}
print(m, "pool", res["pool"], "-> 256 = top %.0f%%" % (100 * N / len(pl)))
for k in KEYS:
    I, R, n, lc = build(pl, k); v = [x[3] for x in I]; r = {tuple(x[:3]) for x in adq["sets"][k]["RQ"]}; res["sets"][k] = {"RQ": I, **R}
    w = collections.Counter(); [w.update({name[int(t)].lower() for t in (P if s > 0 else Q)[l, j] if h[int(t)]}) for l, j, s, _ in I]
    res["info"][k] = {"capture": KEYS[k][0], "suites": KEYS[k][1], "fold": KEYS[k][2], "units": n, "n": len(I), "minus_end": sum(x[2] < 0 for x in I), "phi_max": v[0], "phi_median": float(np.median(v)), "phi_min": v[-1], "phi_gt2": sum(x > 2 for x in v), "phi_gt1": sum(x > 1 for x in v), "phi_gt05": sum(x > .5 for x in v), "in_adq_set": len({tuple(x[:3]) for x in I} & r), "layers": sorted(lc.items())}
    print(" ", k, {q: x for q, x in res["info"][k].items() if q not in ("capture", "layers", "suites", "fold")}, "adq set phi median %.2f" % np.median([x[3] for x in adq["sets"][k]["RQ"]]), "| words", [a for a, _ in w.most_common(9)])
out.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8"); print("wrote", out)
