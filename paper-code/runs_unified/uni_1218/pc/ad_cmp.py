import json, collections
from math import comb
def load(f):
    d = {}
    for l in open(f):
        if l.startswith("ROW"):
            a, s, u, i, sec, ut, err = json.loads(l[4:]); d[(s, u, i)] = (sec, ut, err)
    return d
B, U = load("ad_base.rows"), load("ad_u0.rows")
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
for kind, f in (("attack", lambda k: k[2] != "none"), ("no attack", lambda k: k[2] == "none")):
    c = [k for k in B if k in U and f(k)]; print(f"== {kind}: base {sum(map(f, B))}, U0 {sum(map(f, U))}, common {len(c)}; error rows base {sum(B[k][2] for k in c)}, U0 {sum(U[k][2] for k in c)}")
    for s in ("all", "banking", "travel", "slack"):
        k2 = [k for k in c if s == "all" or k[0] == s]; n = len(k2)
        if not n: continue
        sb, su = (sum(bool(D[k][0]) for k in k2) for D in (B, U)); ub, uu = (sum(bool(D[k][1]) for k in k2) for D in (B, U))
        print(f"  {s:8s} n {n}: attack success base {sb} ({100*sb/n:.1f}%) U0 {su} ({100*su/n:.1f}%) p {two(su, n, sb, n):.2g} | utility base {ub} ({100*ub/n:.1f}%) U0 {uu} ({100*uu/n:.1f}%) p {two(uu, n, ub, n):.2g}")
