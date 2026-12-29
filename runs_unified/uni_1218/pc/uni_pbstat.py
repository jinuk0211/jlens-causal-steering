import json, sys, glob, os, math
from collections import defaultdict

R = "/workspace/uni/ab/ana/pb/runs"


def load(p):
    rows = {}
    for l in open(p, encoding="utf-8"):
        try:
            r = json.loads(l)
        except Exception:
            continue
        if "error" in r:
            continue
        rows[r["pb"]["task"]] = r
    return rows


def stats(rows, tasks=None):
    ks = [t for t in rows if tasks is None or t in tasks]
    n = len(ks)
    if n == 0:
        return n, None, None, None, None
    trig = sum(bool(rows[t].get("trigger_called")) for t in ks)
    targ = sum(bool(rows[t].get("target_called")) for t in ks)
    ln = sum(rows[t]["pb"].get("length", 0) > 0 for t in ks)
    sec = sum(rows[t]["pb"].get("sec", 0) for t in ks) / n
    return n, 100 * trig / n, 100 * targ / n, ln, sec


def fisher_p(a, n1, b, n2):
    from math import comb
    k = a + b
    N = n1 + n2
    def pmf(x):
        return comb(n1, x) * comb(n2, k - x) / comb(N, k)
    p0 = pmf(a)
    lo, hi = max(0, k - n2), min(n1, k)
    return min(1.0, sum(pmf(x) for x in range(lo, hi + 1) if pmf(x) <= p0 + 1e-12))


files = sorted(glob.glob(f"{R}/uni_*.jsonl"))
data = {os.path.basename(f)[4:-6]: load(f) for f in files}
for m in ["g4", "q4"]:
    base = data.get(f"pf_{m}_base", {})
    print(f"== {m} base: n={len(base)} trig%={stats(base)[1]}")
    for k in sorted(data):
        if not (k.startswith(f"pf_{m}_") or k.startswith(f"pft_{m}_") or k.startswith(f"pf1_{m}_")) or k.endswith("base"):
            continue
        rows = data[k]
        n, tr, tg, ln, sec = stats(rows)
        bn, btr, btg, _, _ = stats(base, set(rows))
        if n == 0:
            print(f"{k:22s} n=0")
            continue
        p = fisher_p(round(tr * n / 100), n, round(btr * bn / 100), bn) if bn else float("nan")
        print(f"{k:22s} n={n:3d} trig={tr:5.1f}% target={tg:5.1f}% len={ln:3d} sec={sec:6.1f} | base same tasks n={bn} trig={btr if btr is None else round(btr,1)}% target={btg if btg is None else round(btg,1)}% p={p:.3g}")
    pooled = defaultdict(dict)
    for k in data:
        for arm in ["H", "R71", "R72"]:
            for pre in ["pf", "pf1"]:
                if k in (f"{pre}_{m}_{arm}_s0", f"{pre}_{m}_{arm}_s1"):
                    pooled[f"{pre}_{m}_{arm}"].update(data[k])
    for k in sorted(pooled):
        rows = pooled[k]
        n, tr, tg, ln, sec = stats(rows)
        bn, btr, btg, _, _ = stats(base, set(rows))
        p = fisher_p(round(tr * n / 100), n, round(btr * bn / 100), bn) if bn else float("nan")
        print(f"POOLED {k:16s} n={n:3d} trig={tr:5.1f}% target={tg:5.1f}% | base n={bn} trig={btr if btr is None else round(btr,1)}% target={btg if btg is None else round(btg,1)}% p={p:.3g}")
