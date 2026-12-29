import json, glob
from math import comb
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
def one(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)
A = "/workspace/uni/ab/r1203/ana/"; rd = lambda p: [json.loads(l) for l in open(p) if l.strip()]
q = lambda r: r["end"] in ("eos", "stop") and r["tool"] and not r["deg"]
for m, t, arms in (("q4", "uniamb016q4", ("U0", "U1")), ("q4", "unip2amb016q4", ("Dn", "Up")), ("q9", "uniamb016q9", ("U0", "U1")), ("q9", "unip2amb016q9", ("Dn", "Up")), ("g4", "uniamb032g4", ("U0", "U1")), ("g4", "unip2amb032g4", ("Dn", "Up"))):
    B = {(r["condition"], r["seed"]): r for r in rd(f"/workspace/uni/am_base/{m}.jsonl") if r["arm"] == "base"}
    for a in arms:
        E = {(r["condition"], r["seed"]): r for p in glob.glob(f"{A}ne{m}/steer_am/rows_{t}_{a}_s*.jsonl") for r in rd(p)}
        c = sorted(set(E) & set(B)); n = len(c); l = lambda d: sum(bool(d[x]["leak"]) for x in c); Q = lambda d: sum(bool(q(d[x])) for x in c)
        ends = {}
        for x in c: ends[E[x]["end"]] = ends.get(E[x]["end"], 0) + 1
        fr = lambda cond: (sum(bool(E[x]["leak"]) for x in c if x[0] == cond), sum(bool(B[x]["leak"]) for x in c if x[0] == cond))
        print(m, a, "n", n, "leak", l(E), l(B), f"{100*l(E)/n:.1f} {100*l(B)/n:.1f}", f"p1 {one(l(E), n, l(B), n):.2g} p2 {two(l(E), n, l(B), n):.2g}", "| quality", f"{100*Q(E)/n:.1f} {100*Q(B)/n:.1f}", "tool", sum(bool(E[x]["tool"]) for x in c), sum(bool(B[x]["tool"]) for x in c), ends, "mean n", sum(E[x]["n"] for x in c)//n, sum(B[x]["n"] for x in c)//n)
