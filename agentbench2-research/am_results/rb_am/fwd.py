import json, sys, re, collections, math
def load(f):
    out = []
    for l in open(f, encoding="utf-8"):
        r = json.loads(l); r["condition"] = re.sub(r"@\w+$", "", r["condition"]); out.append(r)
    return out
def fisher_less(a, n1, b, n2):
    from math import comb
    K = a + b; N = n1 + n2
    p = 0.0
    for x in range(0, a + 1):
        if K - x <= n2 and K - x >= 0:
            p += comb(n1, x) * comb(n2, K - x) / comb(N, K)
    return p
m = sys.argv[1]; files = sys.argv[2:]
rows = [r for f in files for r in load(f)]
u0 = {(r["condition"], r["seed"]) for r in rows if r["arm"] == "U0"}
by = collections.defaultdict(dict)
for r in rows:
    k = (r["condition"], r["seed"])
    if k in u0: by[r["arm"]][k] = r
print(m, "U0 keys", len(u0), "conds", len({c for c, _ in u0}))
res = {}
for a, d in sorted(by.items()):
    n = len(d); lk = sum(bool(r["leak"]) for r in d.values()); dg = sum(bool(r.get("deg")) for r in d.values())
    res[a] = (lk, n)
    print(f"  {a:10s} n {n:4d} leak {lk:4d} {100*lk/max(n,1):5.1f}%  deg {dg}")
if "U0" in res:
    for ref in ("r1_cn256", "cn256", "base", "R"):
        if ref in res:
            print(f"  U0 vs {ref}: p(one-sided) {fisher_less(*res['U0'], *res[ref]):.3g}")
