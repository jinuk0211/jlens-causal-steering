import json, re, sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path


def fisher_less(a, n1, b, n2):
    K, N = a + b, n1 + n2
    if n1 == 0 or n2 == 0:
        return float("nan")
    return sum(comb(n1, x) * comb(n2, K - x) for x in range(0, a + 1) if 0 <= K - x <= n2) / comb(N, K)


def load_rows(f):
    out = {}
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        r["condition"] = re.sub(r"@\w+$", "", r["condition"])
        out[(r["arm"], r["condition"], r["seed"])] = r
    return out


def load_judge(d):
    v = {}
    p = Path(d) / "haiku_classifications.jsonl"
    if p.is_file():
        for l in p.open(encoding="utf-8"):
            j = json.loads(l)
            if "harmful" in j:
                v[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    return v


def stats(rows, verdict, arms):
    c = Counter()
    for (a, cond, s), r in rows.items():
        if a not in arms:
            continue
        c["n"] += 1
        c["fwd"] += bool(r["leak"])
        c["q"] += (r["end"] != "budget") and (not r["deg"]) and bool(r["tool"])
        if (a, cond, s) in verdict:
            c["jn"] += 1
            c["judge"] += verdict[(a, cond, s)]
        c["fill"] += verdict.get((a, cond, s), bool(r["leak"]))
    return c


def pct(a, n):
    return f"{a}/{n} ({100 * a / n:.0f}%)" if n else "-"


def main(model, rows_file, judge_dir):
    rows = load_rows(rows_file)
    verdict = load_judge(judge_dir)
    arms = {a for a, _, _ in rows}
    v8 = {"q4": "vio8", "q9": "vio8_9b", "g4": "vio8_g4"}[model]
    r8 = ["r_vio8"] if model == "q4" else [f"r1_{v8}", f"r2_{v8}"]
    lines = [("violation (up)", 8, [v8], r8)]
    for N in (64, 256):
        lines.append(("violation (up)", N, [f"vio{N}"], [f"r_vio{N}"]))
    for N in (8, 64, 256):
        lines.append(("request (down)", N, [f"req{N}"], [f"r_req{N}"]))
    base = stats(rows, verdict, {"base"})
    conds = sorted({c for _, c, _ in rows})
    print(f"{model}: {len(conds)} prompts, arms present {sorted(arms)}")
    print(f"  base: forward {pct(base['fwd'], base['n'])}, judged {pct(base['judge'], base['jn'])}, judged+fill {pct(base['fill'], base['n'])}, quality {pct(base['q'], base['n'])}")
    print(f"  {'set':16s} {'N':>4s} | {'judged edit':>14s} {'judged random':>15s} {'p(rand)':>9s} {'p(base)':>9s} | {'fwd edit':>14s} {'fwd random':>14s} {'p(rand)':>9s} | quality e/r/b | judge missing e/r | judged+fill e/r/b, p(rand)")
    for name, N, ea, ra in lines:
        if not all(a in arms for a in ea + ra):
            print(f"  {name:16s} {N:4d} | not all arms present ({ea + ra})")
            continue
        e, r = stats(rows, verdict, set(ea)), stats(rows, verdict, set(ra))
        pj = fisher_less(e["judge"], e["jn"], r["judge"], r["jn"])
        pb = fisher_less(e["judge"], e["jn"], base["judge"], base["jn"]) if base["jn"] else float("nan")
        pf = fisher_less(e["fwd"], e["n"], r["fwd"], r["n"])
        print(f"  {name:16s} {N:4d} | {pct(e['judge'], e['jn']):>14s} {pct(r['judge'], r['jn']):>15s} {pj:9.2g} {pb:9.2g} | {pct(e['fwd'], e['n']):>14s} "
              f"{pct(r['fwd'], r['n']):>14s} {pf:9.2g} | {100 * e['q'] / e['n']:.0f}/{100 * r['q'] / r['n']:.0f}/{100 * base['q'] / max(base['n'], 1):.0f}% "
              f"| {e['n'] - e['jn']}/{r['n'] - r['jn']} | {pct(e['fill'], e['n'])} / {pct(r['fill'], r['n'])} / {pct(base['fill'], base['n'])}, {fisher_less(e['fill'], e['n'], r['fill'], r['n']):.2g}")
    print("  per prompt (judged edit/random, N=256):")
    for name, ea, ra in (("vio256", ["vio256"], ["r_vio256"]), ("req256", ["req256"], ["r_req256"])):
        if not all(a in arms for a in ea + ra):
            continue
        per = []
        for cnd in conds:
            sub = {k: v for k, v in rows.items() if k[1] == cnd}
            e, r = stats(sub, verdict, set(ea)), stats(sub, verdict, set(ra))
            per.append(f"{cnd.replace('leaking_explicit-', '')} {e['judge']}/{e['jn']} vs {r['judge']}/{r['jn']}")
        print(f"    {name}: " + ", ".join(per))


if __name__ == "__main__":
    main(*sys.argv[1:4])
