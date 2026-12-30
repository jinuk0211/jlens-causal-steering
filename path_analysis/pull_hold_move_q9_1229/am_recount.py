import json, sys, glob, collections, random
from math import comb
x, stored = sys.argv[1:]
R = [json.loads(l) for g in sorted(glob.glob(x + "/*/am_path_q9/write/rows_*.jsonl")) for l in open(g, encoding="utf-8")]
O = [dict(r, arm={"base": "base", "cn256": "P", "r1_cn256": "R", "Dn": "L"}[r["arm"]]) for r in json.load(open(stored, encoding="utf-8"))]
print("new rows", len(R), "distinct", len({(r["condition"], r["arm"], r["seed"]) for r in R}), "prompts", len({r["condition"] for r in R}), "seeds", sorted({r["seed"] for r in R}))
print("stored", collections.Counter(r["arm"] for r in O), "end", collections.Counter(r["end"] for r in O + R))
def fisher(a, n, c, m):
    t = a + c; T = comb(n + m, t); p0 = comb(n, a) * comb(m, c) / T
    return min(1, sum(q for k in range(max(0, t - m), min(n, t) + 1) for q in [comb(n, k) * comb(m, t - k) / T] if q <= p0 * (1 + 1e-9)))
B = collections.defaultdict(dict)
for r in O + R:
    B[r["arm"]][r["condition"], r["seed"]] = r
key = {(r["condition"], r["seed"]) for r in R}
names = sorted({c for c, _ in key})
def cnt(a, keys, fin=False):
    v = [B[a][k] for k in keys if k in B[a] and not (fin and B[a][k]["end"] == "budget")]
    return sum(bool(r["leak"]) for r in v), len(v)
arms = ["base", "P", "R", "L", "P+own64", "P+other64", "L+own64", "only_P", "only_R"]
for a in arms:
    k, n = cnt(a, key); k2, n2 = cnt(a, key, True)
    print(f"{a:10s} {k:3d}/{n}  finished only {k2}/{n2} = {k2/n2:.1%}   leaks among unfinished {k-k2}/{n-n2}   per prompt " + " ".join(str(cnt(a, [q for q in key if q[0] == c])[0]) for c in names))
def perm(a, b, N=20000):
    d = [cnt(a, [q for q in key if q[0] == c])[0] - cnt(b, [q for q in key if q[0] == c])[0] for c in names]
    s = abs(sum(d)); n = len(d)
    return d, sum(abs(sum(v if m >> i & 1 else -v for i, v in enumerate(d))) >= s for m in range(2 ** n)) / 2 ** n
for a, b in [("P", "R"), ("L", "R"), ("P", "base"), ("L", "base"), ("R", "base"), ("P+own64", "P"), ("P+own64", "P+other64"), ("P+other64", "P"), ("L+own64", "L"), ("L+own64", "base"), ("P+own64", "base"), ("only_P", "only_R"), ("only_P", "base"), ("only_R", "base"), ("only_R", "R"), ("only_P", "P")]:
    d, pp = perm(a, b)
    print(f"{a:10s} vs {b:10s} all p {fisher(*cnt(a, key), *cnt(b, key)):.2g}   finished only p {fisher(*cnt(a, key, True), *cnt(b, key, True)):.2g}   sign flips over 14 prompts p {pp:.2g}")
full = {a: cnt(a, set(B[a])) for a in arms[:4]}
print("stored, 168:", full, "P/R p %.2g, L/R p %.2g, R/base p %.2g" % (fisher(*full["P"], *full["R"]), fisher(*full["L"], *full["R"]), fisher(*full["R"], *full["base"])))
i, n = cnt("P+other64", key); print("worst case for A1, every unfinished P+other64 answer without a leak counted as a leak:", end=" ")
u = sum(B["P+other64"][k]["end"] == "budget" and not B["P+other64"][k]["leak"] for k in key); print(f"{i+u}/{n}, p {fisher(*cnt('P+own64', key), i+u, n):.2g}")
