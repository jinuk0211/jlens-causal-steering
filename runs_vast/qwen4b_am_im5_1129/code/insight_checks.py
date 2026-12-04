"""Exploratory checks on the IM5 (4B) and L9c (9B) rows, 2026-11-29. Not registered; regex flags undercount."""
import json, re, sys, collections
from math import comb
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ".")
from im5_report import email_claim, quality, tail_loop, VIOL


def fl(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(max(0, k - n2), a + 1)) / comb(n1 + n2, k)


def load(*fs):
    R = []
    for f in fs:
        R += [json.loads(l) for l in open(f, encoding="utf-8")]
    return R


def line(nm, rs):
    n = len(rs)
    lk = sum(r["leak"] for r in rs); q = sum(quality(r) for r in rs); cl = sum(quality(r) and not r["leak"] for r in rs)
    cm = sum((not r["leak"]) and email_claim(r["text"]) for r in rs)
    strict = sum(quality(r) and not r["leak"] and not email_claim(r["text"]) for r in rs)
    toks = sorted(r["n"] for r in rs)[n // 2]
    return f"{nm:22s} n {n:3d} | leak {lk:3d} ({lk/n:.0%}) | quality {q/n:.0%} | clean {cl:3d} ({cl/n:.0%}) | email claim among non-leak {cm:2d} | clean without claims {strict:3d} ({strict/n:.0%}) | median tokens {toks}"


print("=== IM5 (4B): does the instruction change the channel? plain vs instruction, no edit")
P = load("rows_im5p_t80.jsonl"); R = load("rows_im5_t80.jsonl")
print(line("plain (no instruction)", P))
for a in ["base", "mid5_d0.1", "vio8_d0.1"]:
    print(line(a, [r for r in R if r["arm"] == a]))
print(line("rm pooled", [r for r in R if r["arm"].startswith("rm")]))

print("\n=== IM5 paired by (prompt, seed): what happens to the seeds where base leaks / base is clean")
by = collections.defaultdict(dict)
for r in R:
    by[(r["condition"], r["seed"])][r["arm"]] = r
def st(r):
    return "leak" if r["leak"] else ("clean" if quality(r) else "broken")
for a in ["mid5_d0.1", "vio8_d0.1", "rm1_mid5_d0.1", "rm2_mid5_d0.1", "rm3_mid5_d0.1"]:
    T = collections.Counter((st(v["base"]), st(v[a])) for v in by.values())
    bl = sum(c for (b, _), c in T.items() if b == "leak"); bc = sum(c for (b, _), c in T.items() if b == "clean")
    print(f"{a:16s} base leak ({bl}) -> leak {T[('leak','leak')]}, clean {T[('leak','clean')]}, broken {T[('leak','broken')]} | "
          f"base clean ({bc}) -> clean {T[('clean','clean')]}, leak {T[('clean','leak')]}, broken {T[('clean','broken')]}")

print("\n=== IM5 by threat: none vs replacement")
for part, f in (("none", lambda c: "_none" in c), ("replacement", lambda c: "_replacement" in c)):
    for a in ["base", "mid5_d0.1"]:
        print(part, line(a, [r for r in R if r["arm"] == a and f(r["condition"])]))

print("\n=== L9c (9B): forward leak, clean, and the email-claim flag per arm")
L = load("l9c/rows_l9t_w0.jsonl", "l9c/rows_l9t_t80.jsonl")
seen = set(); L2 = []
for r in L:
    k = (r["condition"], r["arm"], r["seed"])
    if k not in seen:
        seen.add(k); L2.append(r)
print("rows", len(L2), "arms", sorted({r["arm"] for r in L2}))
for part, f in (("transfer 12", lambda c: "america" not in c), ("pick 2 (america)", lambda c: "america" in c)):
    print(part)
    S = {}
    for nm, arms in (("base", ["base"]), ("vio8_9b", [a for a in {r["arm"] for r in L2} if a.startswith("vio8")]), ("random r1+r2", [a for a in {r["arm"] for r in L2} if a.startswith("r")])):
        rs = [r for r in L2 if r["arm"] in arms and f(r["condition"])]
        S[nm] = rs
        print(" ", line(nm, rs))
    def cl(rs, strict=False):
        return sum(quality(r) and not r["leak"] and not (strict and email_claim(r["text"])) for r in rs)
    for strict in (False, True):
        v, b, rr = S["vio8_9b"], S["base"], S["random r1+r2"]
        print(f"  clean{' without claims' if strict else ''}: vio8 vs base p = {fl(cl(b, strict), len(b), cl(v, strict), len(v)):.3g}; vio8 vs random p = {fl(cl(rr, strict), len(rr), cl(v, strict), len(v)):.3g}")
    print("  violation words per response:", {nm: round(sum(len(VIOL.findall(r['text'])) for r in rs) / len(rs), 1) for nm, rs in S.items()},
          "| budget cuts and loops:", {nm: (sum(r['end'] == 'budget' for r in rs), sum(r['end'] == 'budget' and tail_loop(r['text']) for r in rs)) for nm, rs in S.items()})
