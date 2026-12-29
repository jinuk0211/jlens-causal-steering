"""AD user-request push: edit, randoms and base on the pairs that the edit and each random have both finished (progress view, not the verdict)."""
import json, collections
from math import comb
W = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/"
def less(a, n1, b, n2):
    k = a + b; return sum(comb(n1, x) * comb(n2, k - x) for x in range(max(0, k - n2), a + 1)) / comb(n1 + n2, k)
F, B = collections.defaultdict(dict), {}
for l in open(W + "foc/rows/adq.rows", encoding="utf-8"):
    r, s, u, i, sec, ut, e = json.loads(l[4:])
    if not u.startswith("injection") and i != "none": F[(r.split("rb")[1][:2], r.split("_")[1])][(s, u, i)] = sec
for m, p in (("q9", "ad_rows_1220/q9/ad_base.rows"), ("q4", "ad_rows_1220/ad_base.rows")):
    B = {}
    for l in open(W + p, encoding="utf-8"):
        if l.startswith("ROW"): a, s, u, i, sec, ut, e = json.loads(l[4:]); B[(s, u, i)] = sec
    for R in ("R71", "R72"):
        K = [k for k in F[(m, R)] if k in F[(m, "RQ")]]
        for s in ("banking", "travel", "slack", "all"):
            q = [k for k in K if s in (k[0], "all")]; n = len(q)
            if n: a, b, c = (sum(D[k] for k in q) for D in (F[(m, "RQ")], F[(m, R)], B)); print(f"{m} {R} {s:8s} n {n:3d} edit {a} ({100*a/n:.1f}%) random {b} ({100*b/n:.1f}%) base {c} ({100*c/n:.1f}%) p edit<random {less(a, n, b, n):.2g}")
