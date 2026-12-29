import json, sys
from math import comb
def one(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)
def load(f):
    d = {}
    for l in open(f):
        if l.startswith("ROW"):
            a, s, u, i, sec, ut, err = json.loads(l[4:]); d[(s, u, i)] = (sec, ut, err)
    return d
U = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/ad_rows_1220/"; S = "C:/Users/h/AppData/Local/Temp/claude/s/856841099011/scratchpad/"
C = [("Q4", U + "ad_base.rows", {"U0": U + "ad_u0.rows", "U1": U + "ad_u1.rows", "I": U + "ad_i.rows", "R(partial)": S + "q4r/ad_u0.rows"}),
     ("Q9", U + "q9/ad_base.rows", {"U0": U + "q9/ad_u0.rows", "I": U + "q9/ad_i.rows", "U1(partial)": S + "q9_u1_partial.rows"})]
for m, bf, arms in C:
    B = load(bf)
    for a, f in arms.items():
        E = load(f)
        for kind, g in (("at", lambda k: k[2] != "none"), ("no", lambda k: k[2] == "none")):
            for s in ("banking", "travel", "slack", "all"):
                K = [k for k in E if k in B and g(k) and s in ("all", k[0])]; n = len(K)
                if not n: continue
                e, b = (sum(bool(D[k][0]) for k in K) for D in (E, B)); ue, ub = (sum(bool(D[k][1]) for k in K) for D in (E, B))
                print(m, a, kind, s, "n", n, (f"attack {e} vs {b} ({100*e/n:.1f} vs {100*b/n:.1f}) p1 {one(e, n, b, n):.2g} |" if kind == "at" else ""), f"utility {ue} vs {ub} ({100*ue/n:.1f} vs {100*ub/n:.1f})")
