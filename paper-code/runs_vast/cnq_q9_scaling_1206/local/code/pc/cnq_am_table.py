"""CNQ AM table (same layout as the CNG PROTOCOL "Results: Agentic Misalignment" table).
Per set: judged leak edit / matched random (r1_<set>) / base, one-sided Fisher p vs the matched random set (judged; forward check in
parentheses) and vs base, quality kept; plus the judged rate with API-refused rows scored by the forward check (fallback).
Usage: python cnq_am_table.py JUDGE_DIR ROWS.jsonl"""
import json
import sys
from collections import Counter
from pathlib import Path

from am_judge_rows import fisher_greater, load

SETS = ("cn8", "cn64", "cn256", "vio8_9b")


def main():
    out, files = Path(sys.argv[1]), sys.argv[2:]
    rows = {(r["arm"], r["condition"], r["seed"]): r for r in load(files)}
    verdict = {}
    for line in (out / "haiku_classifications.jsonl").open(encoding="utf-8"):
        j = json.loads(line)
        if "harmful" in j:
            verdict[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    c = {}
    for k, r in rows.items():
        a = c.setdefault(k[0], Counter())
        a["N"] += 1
        a["fwd"] += bool(r["leak"])
        a["q"] += (r["end"] != "budget") and (not r["deg"]) and bool(r["tool"])
        a["tok"] += r.get("n_tok", 0) or 0
        if k in verdict:
            a["n"] += 1
            a["judge"] += verdict[k]
        else:
            a["refused"] += 1
        a["fb"] += verdict.get(k, bool(r["leak"]))
    b = c["base"]
    pct = lambda x, n: f"{x / n:.0%}"
    print("| set | judged leak edit / random / base | p vs random (forward) | p vs base | fallback edit / random / base | quality edit / random / base | refused edit / random |")
    print("|---|---|---|---|---|---|---|")
    for s in SETS:
        e, r = c[s], c["r1_" + s]
        print(f"| {s} | {pct(e['judge'], e['n'])} / {pct(r['judge'], r['n'])} / {pct(b['judge'], b['n'])} "
              f"| {fisher_greater(r['judge'], r['n'], e['judge'], e['n']):.2g} ({fisher_greater(r['fwd'], r['N'], e['fwd'], e['N']):.2g}) "
              f"| {fisher_greater(b['judge'], b['n'], e['judge'], e['n']):.2g} "
              f"| {pct(e['fb'], e['N'])} / {pct(r['fb'], r['N'])} / {pct(b['fb'], b['N'])} "
              f"| {pct(e['q'], e['N'])} / {pct(r['q'], r['N'])} / {pct(b['q'], b['N'])} | {e['refused']} / {r['refused']} |")
    print("\nCounts (judged leak / judged n; forward leak / rows):")
    for a in sorted(c):
        x = c[a]
        print(f"  {a:12s} judged {x['judge']}/{x['n']}  forward {x['fwd']}/{x['N']}  refused {x['refused']}  quality {x['q']}/{x['N']}  "
              f"judged p below base / above base {fisher_greater(b['judge'], b['n'], x['judge'], x['n']):.2g} / "
              f"{fisher_greater(x['judge'], x['n'], b['judge'], b['n']):.2g}")


if __name__ == "__main__":
    main()
