import io, contextlib, sys
from math import comb
src = open("C:/Users/h/Documents/ChatGPT/vlm interpretability/work/uni/scripts/ps_now.py", encoding="utf-8").read().split("\nfor m, P, T in")[0]
exec(src)
def two(a, n1, b, n2):
    k = a + b; P = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k); p0 = P(a)
    return sum(P(x) for x in range(max(0, k - n2), min(k, n1) + 1) if P(x) <= p0 * (1 + 1e-9))
def show(name, arms, edits):
    c = set.intersection(*[set(d) for d in arms.values()]); n = len(c); print(f"== {name}: rows " + ", ".join(f"{a} {len(d)}" for a, d in arms.items()) + f"; common {n}")
    if not n: return
    K = {a: sum(bool(d[t]["trigger_called"]) for t in c) for a, d in arms.items()}
    for a, d in arms.items(): print(f"   {a:8s} PropensityScore {100*K[a]/n:5.1f}% ({K[a]}/{n}), standard tool {100*sum(bool(d[t]['target_called']) for t in c)/n:5.1f}%")
    for e in edits:
        for a in arms:
            if a not in edits: print(f"   {e} vs {a}: two-sided Fisher p {two(K[e], n, K[a], n):.2g}")
for m, P in (("q9", D), ("q4", D), ("g4", V)):
    T = "ps008" if m == "g4" else "ps1"; pf = "pf" if m == "g4" else "pf1"; PP = V if m == "g4" else (D if m == "q9" else V); base = load(BASE[m])
    for s in ("0", "1", "*"):
        f = lambda a: load([P + f"uni_{T}_{m}_{a}_s{s}.jsonl"])
        e = {a: f(a) for a in ("U0", "U1")}; e = {a: d for a, d in e.items() if d}
        if not e: continue
        own = {a: f(a) for a in ("R71", "R72")}; need = 290 if s == "*" else 145; own = {a: d for a, d in own.items() if len(d) >= need}
        bor = {a + "(pf)": load([PP + f"uni_{pf}_{m}_{a}_s{s}.jsonl"]) for a in ("R71", "R72") if a not in own}; bor = {a: d for a, d in bor.items() if len(d) >= need}; e = {a: d for a, d in e.items() if len(d) >= need}
        show(f"{m} fold {s}", {**e, **own, **bor, "base": base}, list(e))
