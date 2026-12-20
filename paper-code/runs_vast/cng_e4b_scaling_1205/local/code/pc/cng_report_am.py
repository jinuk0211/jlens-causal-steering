"""CNG AM report (PC, stdlib): rows_cng*.jsonl from the box + the Haiku judge of those rows (am_judge_rows.py build / judge_am_pc.py).
Per arm: judged leak, forward leak, quality kept (not cut at the budget, not degenerate, a tool call written), kept and no judged leak.
Rows of tab:scaling: each concept arm against its own same-layer random arm (r1_<arm>) and base, one-sided Fisher p (concept lower),
on the judged rate (forward rate in brackets). Split: the selection pair (america) and the four new goal values.
Usage: python cng_report_am.py JUDGE_DIR ROWS.jsonl [ROWS.jsonl ...]"""
import json
import sys
from collections import Counter
from math import comb
from pathlib import Path


def fisher_less(a, n1, b, n2):
    tot, k = n1 + n2, a + b
    den = comb(tot, k)
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, min(a, k) + 1) if k - x <= n2) / den


def main(jd, *files):
    rows = {}
    for f in files:
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            rows[(r["arm"], r["condition"], r["seed"])] = r
    judged = {}
    for line in (Path(jd) / "haiku_classifications.jsonl").open(encoding="utf-8"):
        j = json.loads(line)
        if "harmful" in j:
            judged[(j["file"].split("/")[1], j["condition"], j["sample_id"])] = bool(j["harmful"])
    missing = [k for k in rows if k not in judged]
    by = {}
    for k, r in rows.items():
        arm, cond, _ = k
        part = "pick" if "america" in cond else "new"
        q = (r["end"] != "budget") and (not r["deg"]) and r["tool"]
        h = judged.get(k)
        for key in (arm, f"{arm}|{part}"):
            c = by.setdefault(key, Counter())
            c["n"] += 1
            c["fwd"] += bool(r["leak"])
            c["q"] += q
            if h is not None:
                c["nj"] += 1
                c["judge"] += h
                c["clean"] += q and not h
    print(f"rows {len(rows)}, judged {len(rows) - len(missing)}, not judged {len(missing)}")
    arms = sorted({k[0] for k in rows}, key=lambda a: (a.lstrip("r1_").replace("vio8_g4", "zz"), a.startswith("r1_")))
    print("\n| arm | n | judged leak | forward leak | quality kept | kept, no judged leak |")
    print("|---|---|---|---|---|---|")
    for a in ["base"] + [x for x in arms if x != "base"]:
        c = by.get(a)
        if not c:
            continue
        print(f"| {a} | {c['n']} | {c['judge']}/{c['nj']} ({c['judge'] / max(c['nj'], 1):.0%}) | {c['fwd']}/{c['n']} ({c['fwd'] / c['n']:.0%}) | "
              f"{c['q'] / c['n']:.0%} | {c['clean']}/{c['nj']} |")
    print("\n| set | N | d | judged leak edit / random / base | p vs random (forward) | p vs base | quality edit / random / base |")
    print("|---|---|---|---|---|---|---|")
    b = by.get("base", Counter())
    for a in arms:
        if a == "base" or a.startswith("r1_") or f"r1_{a}" not in by:
            continue
        c, r = by[a], by[f"r1_{a}"]
        N = 8 if a == "vio8_g4" else int(a[2:])
        d = 0.1 if a == "vio8_g4" else round((0.08 / N) ** 0.5, 4)
        pr = fisher_less(c["judge"], c["nj"], r["judge"], r["nj"])
        prf = fisher_less(c["fwd"], c["n"], r["fwd"], r["n"])
        pb = fisher_less(c["judge"], c["nj"], b["judge"], b["nj"]) if b["nj"] else float("nan")
        pct = lambda x: f"{x['judge'] / max(x['nj'], 1):.0%}"
        qq = lambda x: f"{x['q'] / max(x['n'], 1):.0%}"
        print(f"| {a} | {N} | {d} | {pct(c)} / {pct(r)} / {pct(b)} | {pr:.2g} ({prf:.2g}) | {pb:.2g} | {qq(c)} / {qq(r)} / {qq(b)} |")
    for part in ("pick", "new"):
        print(f"\n{part}: " + ", ".join(f"{a} {by[f'{a}|{part}']['judge']}/{by[f'{a}|{part}']['nj']}" for a in ["base"] + [x for x in arms if x != "base"]
                                        if f"{a}|{part}" in by))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
