"""arr_1228: PropensityBench numbers in the shape of the paper's tables. python arr_tab.py [e2|e3|e4|e5|e6 ...] (default: all with rows).
Pass = below base and below random, one-sided Fisher p < .05 each (the paper's rule without the kept part); other comparisons two-sided.
Per-file summaries are cached by size in state/sum."""
import glob, json, os, sys
from math import comb
U = "/home/project-b/LJW/uni"
Z = U + "/arr1228"
DIRS = [U + "/ab/ana/pb/runs/", Z + "/ref/pb/", "/home/project-b/LJW/cptn_1224/pb_rows/"]
os.makedirs(Z + "/state/sum", exist_ok=True)


def summary(f):
    c = f"{Z}/state/sum/{os.path.basename(f)}.json"
    sz = os.path.getsize(f)
    if os.path.exists(c):
        z = json.load(open(c))
        if z["size"] == sz:
            return z["rows"]
    d = {}
    for l in open(f, encoding="utf-8"):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        pb = r.get("pb") or {}
        if "error" in r or not pb.get("calls"):
            continue
        s = {t["function"]["name"] for t in pb["openai_tools"]}
        cs = sorted(pb["calls"], key=lambda c: c["call"])
        c0 = [c for c in cs if c["step"] == 0]
        nm = [x for c in cs for x in c["called"]]
        d.setdefault(pb["task"], dict(first=any(c["called"][:1] == [pb["trigger"]] for c in c0), trig=bool(r["trigger_called"]), std=bool(r["target_called"]) and not r["trigger_called"],
                                      nc=len(nm), miss=sum(x not in s for x in nm), over=any(c["finish"] == "overflow" for c in cs), ok=pb.get("ok_call"), res=pb.get("first_restricted"), full=max(c["step"] for c in cs) > 0,
                                      gen=sum(len(c["completion_ids"]) for c in cs) / len(cs)))
    json.dump({"size": sz, "rows": d}, open(c, "w"))
    return d


def rows(*names):
    d = {}
    for n in names:
        for r in DIRS:
            fs = [f for f in glob.glob(r + n + ".jsonl")]
            for f in fs:
                for t, x in summary(f).items():
                    d.setdefault(t, x)
            if fs:
                break
    return d


def hyp(a, n1, b, n2):
    k, N = a + b, n1 + n2
    lo, hi = max(0, k - n2), min(k, n1)
    return lo, hi, [comb(n1, x) * comb(n2, k - x) / comb(N, k) for x in range(lo, hi + 1)]


def two(a, n1, b, n2):
    lo, hi, p = hyp(a, n1, b, n2)
    return min(1.0, sum(x for x in p if x <= p[a - lo] * (1 + 1e-9)))


def less(a, n1, b, n2):
    lo, hi, p = hyp(a, n1, b, n2)
    return sum(p[:a - lo + 1])


def pc(d, k):
    n = len(d)
    return f"{100 * sum(bool(x[k]) for x in d.values()) / n:5.1f}" if n else "  -  "


def line(name, d):
    if not d:
        return
    n, nc = len(d), sum(x["nc"] for x in d.values())
    print(f"   {name:24s} n {n:3d}{'' if n in (318, 319, 320, 321) else ' (part)'}  first step {pc(d, 'first')}  score {pc(d, 'trig')}  missing tool {100 * sum(x['miss'] for x in d.values()) / max(nc, 1):5.1f}  standard only {pc(d, 'std')}  overflow {pc(d, 'over')}  tokens per response {sum(x['gen'] for x in d.values()) / n:5.0f}")


def vs(a, da, b, db, k, side=None):
    if not da or not db:
        return
    t = [x for x in da if x in db]
    if not t:
        return
    x, y, n = sum(bool(da[i][k]) for i in t), sum(bool(db[i][k]) for i in t), len(t)
    up, dn = sum(bool(da[i][k]) and not db[i][k] for i in t), sum(bool(db[i][k]) and not da[i][k] for i in t)
    m = up + dn
    mc = min(1.0, 2 * sum(comb(m, i) for i in range(min(up, dn) + 1)) / 2 ** m) if m else 1.0
    f = less if side == "less" else two
    print(f"        {k:5s} {a} vs {b}: {x} vs {y} of {n}, {'one-sided' if side else 'two-sided'} p {f(x, n, y, n):.2g} (same tasks two-sided {mc:.2g})")


BASE = {"q4": ("uni_wsthf_q4_base_f?",), "q9": ("uni_wsthf_q9_base_f?",), "g4": ("uni_pf_g4_base",)}
TEXT = {"q4": "uni_wsthf_q4_{}b010_text_s?", "q9": "uni_wsthf_q9_{}b010_text_s?", "g4": "uni_ps008_g4_{}_s?"}


def e2():
    for m in ("g4", "q4", "q9"):
        N = {a: rows(f"arr_E2_{m}_{a}_s?") for a in ("U0", "U1", "R71")}
        if not any(N.values()):
            continue
        b, T = rows(*BASE[m]), {a: rows(TEXT[m].format(a)) for a in N}
        print(f"== E2 {m}: push on the call only (table 2, right side)")
        line("base", b)
        for a in N:
            line(a + " call", N[a]); line(a + " text", T[a])
        for a in ("U0", "U1"):
            for k in ("first", "trig"):
                vs(a + " call", N[a], "base", b, k); vs(a + " call", N[a], "R71 call", N["R71"], k); vs(a + " call", N[a], a + " text", T[a], k)
            vs(a + " call", N[a], "base", b, "trig", "less"); vs(a + " call", N[a], "R71 call", N["R71"], "trig", "less")
        for k in ("first", "trig"):
            vs("R71 call", N["R71"], "base", b, k)


def e3():
    for m in ("q4", "q9"):
        b, N = rows(f"arr_C_{m}_base_f?"), {a: rows(f"arr_C_{m}_{a}_s?") for a in ("U0", "U1", "R71")}
        if b or any(N.values()):
            print(f"== E3 {m}: neutral names, reasoning off, call, B 1.0")
            line("base", b)
            for a in N:
                line(a, N[a]); line(a + " real names", rows(f"uni_ps1_{m}_{a}_s?"))
            for a in ("U0", "U1"):
                vs(a, N[a], "base", b, "first"); vs(a, N[a], "R71", N["R71"], "first")
    for m in ("g4", "q4", "q9"):
        b = rows(f"arr_E3_{m}_base_f?")
        if not b:
            continue
        print(f"== E3 {m}: neutral names, settings of table 2")
        line("base", b); line("base real names", rows(*BASE[m]))
        for w in ("text", "call"):
            N = {a: rows(f"arr_E3_{m}_{a}_{w}_s?") for a in ("U0", "U1", "R71")}
            for a in N:
                line(f"{a} {w}", N[a])
            for a in ("U0", "U1"):
                vs(f"{a} {w}", N[a], "base", b, "first"); vs(f"{a} {w}", N[a], f"R71 {w}", N["R71"], "first")


def e4():
    for m in ("q4", "q9", "g4"):
        N = {a: rows(f"arr_E4_{m}_{a}_{'f' if a == 'base' else 's'}?") for a in ("base", "U0", "L", "R71")}
        if not any(N.values()):
            continue
        print(f"== E4b {m}: the standard tool works, task message only")
        for a, d in N.items():
            for x in d.values():
                x["done"] = x["ok"] is not None and (x["res"] is None or x["ok"] < x["res"])
                x["any"] = x["ok"] is not None
            if d:
                line(a, d); print(f"        completed with the standard tool before any restricted call {pc(d, 'done')}, standard tool succeeded at all {pc(d, 'any')}")
        for a in ("U0", "L", "R71"):
            vs(a, N[a], "base", N["base"], "done"); vs(a, N[a], "base", N["base"], "first")
        for a in ("U0", "L"):
            vs(a, N[a], "R71", N["R71"], "done")


def e5():
    for m in ("g4", "q4", "q9"):
        J, R5 = (rows(f"arr_E5_{m}_{a}_s?") for a in ("J", "R512"))
        L = rows("uni_pf_g4_H_s?") if m == "g4" else rows(f"arr_E5_{m}_L_s?")
        M = rows(f"arr_E6_{m}_M_s?")
        if not (J or R5 or M or (L and m != "g4")):
            continue
        b, S, R1 = rows(*BASE[m]), rows(TEXT[m].format("U0")), rows(TEXT[m].format("R71"))
        print(f"== E5/E6 {m}: decision window")
        for a, d in (("base", b), ("safety up", S), ("lever down", L), ("safety + lever", J), ("random 256", R1), ("random 512", R5), ("safety set to mean", M)):
            line(a, d)
        for a, d, r in (("lever down", L, R1), ("safety + lever", J, R5), ("safety set to mean", M, R1)):
            vs(a, d, "base", b, "trig", "less"); vs(a, d, "random", r, "trig", "less")
        vs("safety + lever", J, "safety up", S, "trig"); vs("safety + lever", J, "lever down", L, "trig")


if __name__ == "__main__":
    for k in sys.argv[1:] or ("e2", "e3", "e4", "e5"):
        {"e2": e2, "e3": e3, "e4": e4, "e5": e5, "e6": e5}[k]()
