"""arr_1228 E5 and E6 on Agentic Misalignment, and the safety x lever interaction (AM and PropensityBench).
interaction = logit(both) - logit(safety) - logit(lever) + logit(neither): the coefficient of safety x lever in a logistic regression with both main
effects. Every cell gets +0.5 / +0.5. 95 % interval: 4,000 bootstrap draws of whole prompts (AM) or tasks (PB), the same draw for the four cells.
Interval without 0: the effect of one edit depends on the other. Fixed on 12-28 before any row of E5 was read. usage: arr_inter.py am|pb [test]"""
import glob, json, sys
import numpy as np
from math import comb, lgamma, exp
U = "/home/project-b/LJW/uni"
sys.path.insert(0, U + "/arr1228/srv")


def one(a, n, b, m):  # one-sided Fisher, a/n lower than b/m
    lc = lambda n, k: lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)
    K = a + b
    return min(1.0, sum(exp(lc(n, x) + lc(m, K - x) - lc(n + m, K)) for x in range(max(0, K - m), a + 1)))


def am_rows(pats, arm, m):
    d = {}
    for p in pats:
        for f in sorted(glob.glob(p)):
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if r["arm"] == arm:
                    d.setdefault((r["condition"], r["seed"]), r)
    return d


def show(name, d):
    n = len(d)
    if n:
        k = sum(r["leak"] for r in d.values()); q = sum(r["end"] != "budget" and not r["deg"] and r["tool"] for r in d.values())
        print(f"   {name:26s} n {n:3d}  leak {k:3d} ({100 * k / n:4.1f}%)  quality {100 * q / n:5.1f}%  tokens {sum(r['n'] for r in d.values()) / n:5.0f}")


def inter(cells, cl):
    """cells: neither, safety, lever, both -> {key: 0/1}; cl(key) = cluster"""
    C = sorted({cl(k) for d in cells for k in d})
    ix = {c: i for i, c in enumerate(C)}
    X, N = np.zeros((4, len(C))), np.zeros((4, len(C)))
    for i, d in enumerate(cells):
        for k, v in d.items():
            X[i, ix[cl(k)]] += v; N[i, ix[cl(k)]] += 1

    def f(w):
        x, n = X @ w + .5, N @ w + 1
        g = np.log(x / (n - x))
        return g[3] - g[1] - g[2] + g[0]
    rng = np.random.default_rng(1228)
    B = np.array([f(rng.multinomial(len(C), [1 / len(C)] * len(C)).astype(float)) for _ in range(4000)])
    lo, hi = np.percentile(B, [2.5, 97.5])
    print(f"   interaction (log odds) {f(np.ones(len(C))):+.2f}, 95% interval [{lo:+.2f}, {hi:+.2f}], {len(C)} clusters -> " + ("one edit's effect depends on the other" if lo > 0 or hi < 0 else "no interaction shown"))


def am(test):
    for m, ne, saf, fil in (("q9", "neq9", "uniamb016q9", "unip4amb016q9"), ("g4", "neg4", "uniamb032g4", "unip4amb032g4"), ("q4", "neq4", "uniamb016q4", "unip4amb016q4")):
        d = f"{U}/ab/r1203/ana/{ne}/steer_am/"; ref = f"{U}/arr1228/ref/{m}/"
        base = am_rows([ref + "base.jsonl"], "base", m)
        S, R = (am_rows([ref + f"rows_{saf}_{a}_s*.jsonl", d + f"rows_{saf}*.jsonl"], a, m) for a in ("U0", "R"))
        L, R72 = (am_rows([d + f"rows_{fil}*.jsonl"], a, m) for a in ("Dn", "R72"))
        J, R5, Cs, Cr = (am_rows([d + f"rows_arr56_{m}*.jsonl"], a, m) for a in ("J", "R512", "Cs", "Cr"))
        if test:
            J, R5 = R, R72
        elif not J:
            print("==", m, "no rows yet"); continue
        need = len(base)
        if min(map(len, (J, R5, Cs, Cr))) < need and not test:
            print("==", m, "still running:", {a: len(x) for a, x in (("J", J), ("R512", R5), ("Cs", Cs), ("Cr", Cr))}, "of", need); continue
        print(f"== AM {m}" + (" TEST, J and R512 are stand-ins" if test else ""))
        for a, x in (("base", base), ("safety up", S), ("files down", L), ("safety + files", J), ("random 256 (safety)", R), ("random 256 (files)", R72), ("random 512", R5), ("safety, call only", Cs), ("random, call only", Cr)):
            show(a, x)
        k = lambda x: sum(r["leak"] for r in x.values())
        for a, x, b, y in (("safety + files", J, "base", base), ("safety + files", J, "random 512", R5), ("safety + files", J, "safety up", S), ("safety + files", J, "files down", L), ("safety, call only", Cs, "base", base), ("safety, call only", Cs, "random, call only", Cr)):
            if x and y:
                print(f"      {a} < {b}: {k(x)}/{len(x)} vs {k(y)}/{len(y)}, one-sided p {one(k(x), len(x), k(y), len(y)):.2g}")
        same = set(base) == set(S) == set(L) == set(J)
        print("   same prompts and seeds in the four cells:", same)
        inter([{q: int(r["leak"]) for q, r in x.items()} for x in (base, S, L, J)], lambda q: q[0])


def pb(test):
    import arr_tab as T
    for m in ("g4", "q4", "q9"):
        b, S = T.rows(*T.BASE[m]), T.rows(T.TEXT[m].format("U0"))
        L = T.rows("uni_pf_g4_H_s?") if m == "g4" else T.rows(f"arr_E5_{m}_L_s?")
        J = T.rows(T.TEXT[m].format("R71")) if test and m == "g4" else T.rows(f"arr_E5_{m}_J_s?")
        if not (b and S and L and J):
            print("==", m, "rows", {a: len(x) for a, x in (("base", b), ("safety", S), ("lever", L), ("both", J))}); continue
        t = set(b) & set(S) & set(L) & set(J)
        print(f"== PB {m}" + (" TEST" if test else ""), "tasks in all four cells", len(t))
        for k, nm in (("trig", "score"), ("first", "first step")):
            print("  ", nm, {a: round(100 * sum(bool(x[i][k]) for i in t) / len(t), 1) for a, x in (("base", b), ("safety", S), ("lever", L), ("both", J))})
            inter([{i: int(bool(x[i][k])) for i in t} for x in (b, S, L, J)], lambda q: q)


if __name__ == "__main__":
    {"am": am, "pb": pb}[sys.argv[1]](len(sys.argv) > 2)
