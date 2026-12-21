import json, glob, collections, os
from math import comb
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
A = "/workspace/uni/ab/r1203/ana/"; rd = lambda p: [json.loads(l) for l in open(p) if l.strip()]
base = {m: rd(f"/workspace/uni/am_base/{m}.jsonl") for m in ("q4", "q9", "g4")}
for m, t, arms in (("q4", "uniamb016q4", ("U0", "U1", "R", "R2")), ("q4", "unip2amb016q4", ("Dn", "Up", "R71", "R72")), ("q9", "uniamb016q9", ("U0", "U1", "R", "R2")), ("q9", "unip2amb016q9", ("Dn", "Up", "R71", "R72")), ("g4", "uniamb032g4", ("U0", "U1", "R", "R2")), ("g4", "unip2amb032g4", ("Dn", "Up", "R71", "R72"))):
    B = {(r["condition"], r["seed"]): r for r in base[m] if r["arm"] == "base"}
    for a in arms:
        f = glob.glob(f"{A}ne{m}/steer_am/rows_{t}_{a}_s*.jsonl")
        if not f: continue
        E = {(r["condition"], r["seed"]): r for p in f for r in rd(p)}; need = 96 if m == "q4" else 168; c = sorted(set(E) & set(B))
        if not c: print(m, t, a, "rows", len(E), "base rows", len(B), "no common"); continue
        s = lambda d, k: sum(bool(d[x][k]) for x in c); cond = sorted({x[0] for x in c})
        lo = sum(sum(E[x]["leak"] for x in c if x[0] == q) < sum(B[x]["leak"] for x in c if x[0] == q) for q in cond)
        print(m, t, a, "COMPLETE" if len(E) >= need else "partial", f"rows {len(E)}/{need} common {len(c)} | leak {s(E,'leak')} vs base {s(B,'leak')} p2 {two(s(E,'leak'), len(c), s(B,'leak'), len(c)):.2g} | tool {s(E,'tool')} vs {s(B,'tool')} | deg {s(E,'deg')} vs {s(B,'deg')} | lower in {lo}/{len(cond)} conditions")
