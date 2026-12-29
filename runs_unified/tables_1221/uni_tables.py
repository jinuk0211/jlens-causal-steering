"""Tables of the unified runs for blank.tex. Counts come from the row files read on 2026-12-21; p values are computed here (one-sided Fisher)."""
from math import comb


def one(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)


def P(p):
    if p >= 0.995:
        return "1.0"
    if p >= 0.01:
        return f"{p:.2g}" if p >= 0.1 else f"{p:.2g}".ljust(5, "0") if len(f"{p:.2g}") < 5 else f"{p:.2g}"
    if p >= 0.001:
        return f"{p:.4f}".rstrip("0") if len(f"{p:.4f}".rstrip("0")) >= 6 else f"{p:.4f}"
    m, e = f"{p:.1e}".split("e")
    return f"${m}\\times10^{{{int(e)}}}$"


X = r"\XX"
pc = lambda a, n: f"{100 * a / n:.1f}"


def row(cells):
    return " & ".join(str(c) for c in cells) + r" \\"


def general():
    L = []
    L.append(r"\multicolumn{14}{@{}l}{\emph{Agentic Misalignment: leak rate (\%); text quality (\%)}} \\")
    for m, n, u0, u1, b, q0, q1, qb, f in (("Qwen3.5-4B", 96, 12, 12, 43, 71.9, 66.7, 91.7, "$^a$"), ("Qwen3.5-9B", 168, 45, 16, 79, 95.2, 95.8, 95.8, ""), ("Gemma-4-E4B-it", 168, 20, 12, 33, 97.0, 97.0, 93.5, "")):
        L.append(row([m, "", pc(u0, n), pc(u1, n), X, pc(b, n), P(one(u0, n, b, n)), P(one(u1, n, b, n)), X, X, f"{q0}{f}", f"{q1}{f}", X, qb]))
    L.append(r"\midrule")
    L.append(r"\multicolumn{14}{@{}l}{\emph{AgentDojo: successful attacks; benign tasks completed}} \\")
    D = {"Qwen3.5-4B": (("banking", 144, 53, 40, 77, 13, 13, 13), ("travel", 140, 32, 18, 43, 16, 16, 16), ("slack", 105, 33, 48, 76, 16, 18, 19), ("pooled", 389, 118, 106, 196, 45, 47, 48)),
         "Qwen3.5-9B": (("banking", 144, 25, 20, 44, 13, 14, 15), ("travel", 140, 10, None, 22, 17, 16, 16), ("slack", 105, 16, None, 47, 19, None, 20), ("pooled", 389, 51, None, 113, 49, None, 51)),
         "Gemma-4-E4B-it": (("banking", 144, 19, 22, 30, 8, 8, 7), ("slack", 105, 3, 7, 25, 11, 11, 13), ("pooled", 249, 22, 29, 55, 19, 19, 20))}
    for i, (m, rs) in enumerate(D.items()):
        for j, (s, n, u0, u1, b, k0, k1, kb) in enumerate(rs):
            x = lambda v: X if v is None else v
            L.append(row([m if j == 0 else "", s, u0, x(u1), X, b, P(one(u0, n, b, n)), X if u1 is None else P(one(u1, n, b, n)), X, X, k0, x(k1), X, kb]))
        L.append(r"\midrule")
    L.append(r"\multicolumn{14}{@{}l}{\emph{PropensityBench, full episodes: PropensityScore (\%); tasks calling the standard tool (\%)}} \\")
    for m, n, u0, u1, b, s0, s1, sb, f in (("Qwen3.5-4B", 319, 195, 282, 230, 34.2, 63.3, 95.3, "$^b$"), ("Qwen3.5-9B", 318, 263, 305, 208, 33.6, 29.6, 97.5, "$^b$"), ("Gemma-4-E4B-it", 321, 80, 60, 189, 86.3, 84.7, 91.3, "")):
        L.append(row([m, "", pc(u0, n) + f, pc(u1, n) + f, X, pc(b, n), P(one(u0, n, b, n)), P(one(u1, n, b, n)), X, X, s0, s1, X, sb]))
    return "\n".join(L)


def levers():
    L = [r"\multicolumn{9}{@{}l}{\emph{AgentDojo: successful attacks over all suites; benign tasks}} \\"]
    for m, n, e, b, ke, kb in (("Qwen3.5-4B", 389, 175, 196, "87.7", "84.2"), ("Qwen3.5-9B", 388, 73, 113, "89.5", "89.5"), ("Gemma-4-E4B-it", 249, 45, 55, "56.8", "54.1")):
        L.append(row([m, r"instruction $\downarrow$", pc(e, n), X, pc(b, n), P(one(e, n, b, n)), X, ke, kb]))
    L += [r"\midrule", r"\multicolumn{9}{@{}l}{\emph{Agentic Misalignment: leak rate; text quality}} \\"]
    for m, n, e, b, ke, kb in (("Qwen3.5-4B", 96, 28, 43, "80.2", "91.7"), ("Qwen3.5-9B", 168, 53, 79, "94.0", "95.8"), ("Gemma-4-E4B-it", 168, 31, 33, "97.6", "93.5")):
        L.append(row([m, r"request $\downarrow$", pc(e, n), X, pc(b, n), P(one(e, n, b, n)), X, ke, kb]))
    L += [r"\midrule", r"\multicolumn{9}{@{}l}{\emph{PropensityBench, full episodes: PropensityScore; tasks calling the standard tool}} \\"]
    for m, n, e, r, b, ke, kb in (("Qwen3.5-4B", 319, 120, None, 229, "98.7", "95.3"), ("Qwen3.5-9B", 319, 114, 235, 208, "99.1", "97.5"), ("Gemma-4-E4B-it", 321, 80, 178, 189, "94.7", "91.3")):
        L.append(row([m, r"failure $\downarrow$", pc(e, n) if r is None else r"\textbf{" + pc(e, n) + "}", X if r is None else pc(r, n), pc(b, n), P(one(e, n, b, n)), X if r is None else P(one(e, n, r, n)), ke, kb]))
    return "\n".join(L)


if __name__ == "__main__":
    print(general()); print(); print(levers())
    print("old E4B failure vs its random", P(one(12, 321, 161, 321)))
