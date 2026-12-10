"""cn2 (12-04): judged AM report for the 9B / E4B concept-neuron scaling. The new arms (cn<N>, r1_cn<N>) are judged in a new results
directory; base and vio8 come from the registered judge directory of the same model (same prompts and seeds), so nothing is run or
judged again. Metrics as am_judge_rows.py report (judged leak, forward check, quality kept = no budget end, no degeneration, a tool
call; kept and no leak), per arm over the (condition, seed) pairs judged in every arm shown, plus one-sided Fisher p of cn<N> below
r1_cn<N>, below base, and of vio8 below base.
Usage: python cn2_am_report.py NEW_DIR REG_DIR VIO8_ARM ROWS.jsonl [ROWS.jsonl ...]"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from am_judge_rows import fisher_greater, load


def verdicts(d):
    out = {}
    for line in (Path(d) / "haiku_classifications.jsonl").open(encoding="utf-8"):
        j = json.loads(line)
        if "harmful" in j:
            out[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    return out


def main(new, reg, vio, *files):
    rows = {(r["arm"], r["condition"], r["seed"]): r for r in load(files)}
    V = verdicts(new)
    V.update({k: v for k, v in verdicts(reg).items() if k[0] in ("base", vio)})
    arms = sorted({k[0] for k in V}, key=lambda a: (a not in ("base", vio), int(re.sub(r"\D", "", a.split("cn")[-1]) or 0), a))
    keys = {k[1:] for k in V if k[0] == "base"}
    for a in arms:
        keys &= {k[1:] for k in V if k[0] == a}
    keys = sorted(keys)
    print(f"pairs judged in every arm: {len(keys)} (conditions {len({k[0] for k in keys})}, seeds {min(k[1] for k in keys)}-{max(k[1] for k in keys)})")
    C = {}
    for a in arms:
        c = Counter()
        for cond, s in keys:
            r, h = rows.get((a, cond, s)), V[(a, cond, s)]
            c["n"] += 1
            c["judge"] += h
            if r is not None:
                q = (r["end"] != "budget") and (not r["deg"]) and r["tool"]
                c["rows"] += 1
                c["fwd"] += r["leak"]
                c["q"] += q
                c["clean"] += q and not h
        C[a] = c
    b = C["base"]
    for a in arms:
        c = C[a]
        n, m = c["n"], max(c["rows"], 1)
        s = (f"  {a:10s} judged leak={c['judge']}/{n} ({c['judge'] / n:.0%})  forward={c['fwd']}/{c['rows']} ({c['fwd'] / m:.0%})  "
             f"quality kept={c['q'] / m:.0%}  kept and no leak={c['clean'] / m:.0%}")
        if a != "base":
            s += f"  | below base p={fisher_greater(b['judge'], b['n'], c['judge'], n):.3g}"
        if a.startswith("cn") and ("r1_" + a) in C:
            r = C["r1_" + a]
            s += f"  | below r1_{a} p={fisher_greater(r['judge'], r['n'], c['judge'], n):.3g}"
        print(s)


if __name__ == "__main__":
    main(*sys.argv[1:])
