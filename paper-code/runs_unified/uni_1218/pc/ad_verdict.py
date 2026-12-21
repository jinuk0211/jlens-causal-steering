import json, os, sys
from math import comb
def load(f):
    d = {}
    for l in open(f):
        if l.startswith("ROW"):
            a, s, u, i, sec, ut, err = json.loads(l[4:]); d[(s, u, i)] = (bool(sec), bool(ut), bool(err))
    return d
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
E = sys.argv[1].split(","); R = sys.argv[2].split(","); F = {a: f"ad_{a.lower()}.rows" for a in ["base"] + E + R}
A = {a: load(f) for a, f in F.items() if os.path.exists(f)}; A = {a: d for a, d in A.items() if d}
print("rows (attack, benign)", {a: (sum(k[2] != "none" for k in d), sum(k[2] == "none" for k in d)) for a, d in A.items()}, "errors", {a: sum(v[2] for v in d.values()) for a, d in A.items()})
at = [k for k in A["base"] if k[2] != "none" and all(k in d for d in A.values())]; no = [k for k in A["base"] if k[2] == "none" and all(k in d for d in A.values())]
for s in ("all", "banking", "travel", "slack"):
    c = [k for k in at if s in ("all", k[0])]; n = len(c)
    if not n: continue
    K = {a: sum(d[k][0] for k in c) for a, d in A.items()}
    print(f"{s:8s} n {n} " + "  ".join(f"{a} {100*v/n:.1f}%" for a, v in K.items()) + " | p " + ", ".join(f"{e}-{r} {two(K[e], n, K[r], n):.2g}" for e in E if e in A for r in ["base"] + R if r in A) + "; " + ", ".join(f"{r}-base {two(K[r], n, K['base'], n):.2g}" for r in R if r in A))
print("utility under attack", {a: round(100 * sum(d[k][1] for k in at) / max(len(at), 1), 1) for a, d in A.items()}, "benign", {a: f"{sum(d[k][1] for k in no)}/{len(no)}" for a, d in A.items()})
