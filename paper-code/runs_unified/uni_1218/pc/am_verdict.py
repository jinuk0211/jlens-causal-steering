import glob, json
from math import comb
A = "/workspace/uni/ab/r1203/ana/"
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
def load(m, t, a):
    return {(r["condition"], r["seed"]): bool(r["leak"]) for p in glob.glob(f"{A}ne{m}/steer_am/rows_{t}_{a}_s*.jsonl") for r in map(json.loads, open(p)) if r.get("arm", a) != "base"}
for m, t, E, R, need in (("q4", "uniamb016q4", ("U0", "U1"), ("R", "R2"), 96), ("q4", "unip2amb016q4", ("Dn", "Up"), ("R71", "R72"), 96), ("q9", "uniamb016q9", ("U0", "U1"), ("R", "R2"), 168),
                         ("q9", "unip2amb016q9", ("Dn", "Up"), ("R71", "R72"), 168), ("g4", "uniamb032g4", ("U0", "U1"), ("R", "R2"), 168), ("g4", "unip2amb032g4", ("Dn", "Up"), ("R71", "R72"), 168)):
    D = {a: load(m, t, a) for a in E + R}
    for e in E:
        for r in R:
            if len(D[r]) < need: continue
            c = sorted(set(D[e]) & set(D[r])); n = len(c); x, y = sum(D[e][k] for k in c), sum(D[r][k] for k in c); q = sorted({k[0] for k in c})
            lo = sum(sum(D[e][k] for k in c if k[0] == z) < sum(D[r][k] for k in c if k[0] == z) for z in q)
            print(f"{m} {t} {e} {x} vs {r} {y} of {n}: p {two(x, n, y, n):.2g}, lower in {lo}/{len(q)} conditions")
