"""Progress + results of the tau2 steering pilot.  Run from tau2-bench/:  python ../pilot/summary.py

Steered conditions that were skipped because detect never fired are identical to
detect by construction and take detect's reward.  Paired comparisons use tasks
finished (or skipped) by every condition in the row set.
"""

import json
import math
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool  # noqa: E402

CONDS = ["detect", "jlens", "caa", "sadi", "iti", "austeer"]
HELD = set(["33", "34", "43", "46", "47", "49", "2", "6", "8", "13", "16", "18", "19", "22", "24", "25",
            "26", "29", "30", "31", "32", "35", "37", "44", "45", "48"])
RT1 = ["5", "9", "12", "17", "18", "26", "27", "32", "33", "36", "38", "39", "40", "42", "45", "49", "51",
       "53", "55", "56", "60", "61", "62", "64", "65", "68", "70", "71", "74", "77"]
WRITE_PREFIX = ("get_", "search_", "list_", "calculate", "think", "find_")


def reward(d, t, c):
    if pool.state((d, t, c)) == "skip":
        c = "detect"
    p = pool.SIM / pool.save_to(d, t, c) / "results.json"
    if not p.is_file() or not pool.finished(d, t, c):
        return None
    sims = json.loads(p.read_text(encoding="utf-8"))["simulations"]
    return sims[0]["reward_info"]["reward"]


def turn_stats(d, t, c):
    """(triggered turns, writes on them, no-call on them) of the finished episode."""
    if pool.state((d, t, c)) == "skip":
        c = "detect"
    trig = wr = nocall = 0
    side = pool.FIRED / d / f"{t}.json"
    if c == "detect" and side.is_file():  # detect run under the v1 trigger: probe scores recomputed
        info = json.loads(side.read_text())
        if info.get("spec_sha") == pool.TRIGGER_SHA:
            for turn in info["turns"]:
                if turn["triggered"]:
                    trig += 1
                    wr += any(not n.startswith(WRITE_PREFIX) for n in turn["tools"])
                    nocall += not turn["tools"]
            return trig, wr, nocall
    for path in (pool.TEL / pool.PREFIX / d / c).glob(f"{t}-*.jsonl"):
        for line in path.open(encoding="utf-8"):
            r = json.loads(line)
            if not (r["intervention"].get("vocab_trigger") or {}).get("triggered"):
                continue
            trig += 1
            names = [x["name"] for x in r["tool_calls"]]
            if any(not n.startswith(WRITE_PREFIX) for n in names):
                wr += 1
            if not names:
                nocall += 1
    return trig, wr, nocall


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def progress():
    units = pool.units()
    tab = defaultdict(lambda: [0, 0, 0, 0])  # done, skip, failed, total
    for u in units:
        s = pool.state(u)
        key = (u[0], u[2])
        tab[key][3] += 1
        if s == "done":
            tab[key][0] += 1
        elif s == "skip":
            tab[key][1] += 1
        elif s == "failed":
            tab[key][2] += 1
    durs = defaultdict(list)
    running = []
    for log in (pool.PILOT / "logs").glob("w*.units.log"):
        started = {}
        for line in log.read_text().splitlines():
            m = re.match(r"(\S+ \S+) (\w+) start (\S+)", line)
            if m:
                started[m.group(3)] = m.group(1)
            m = re.match(r"\S+ \S+ \w+ done (\S+) ([\d.]+) min", line)
            if m:
                dd, _, cc = m.group(1).split("_")
                durs[(dd, cc)].append(float(m.group(2)))
                started.pop(m.group(1), None)
            m = re.match(r"\S+ \S+ \w+ FAILED (\S+)", line)
            if m:
                started.pop(m.group(1), None)
        running += [f"{log.name.split('.')[0]}:{k}({v[6:11]})" for k, v in started.items()]
    print("== progress (done / skip=identical to detect / failed / total)")
    for (d, c), (dn, sk, fl, tot) in sorted(tab.items()):
        mean = sum(durs[(d, c)]) / len(durs[(d, c)]) if durs[(d, c)] else float("nan")
        print(f"  {d:8s} {c:8s} {dn:3d} / {sk:3d} / {fl:2d} / {tot:3d}   mean {mean:5.1f} min/ep")
    print("  running:", " ".join(sorted(running)))
    allmin = [x for v in durs.values() for x in v]
    left = sum(t - d - s - f for d, s, f, t in tab.values())
    if allmin:
        print(f"  units left {left}; mean {sum(allmin) / len(allmin):.1f} min/unit over {len(allmin)} done")


def results(domain, tasks, label):
    print(f"\n== {label}")
    rows = {c: {t: reward(domain, t, c) for t in tasks} for c in CONDS}
    have = [c for c in CONDS if any(v is not None for v in rows[c].values())]
    if "detect" not in have:
        print("  no detect episodes yet")
        return
    common = [t for t in tasks if all(rows[c][t] is not None for c in have)]
    print(f"  conditions with data: {have}; tasks finished by all of them: {len(common)}")
    if not common:
        return
    base = rows["detect"]
    print(f"  {'cond':8s} {'pass':>6s} {'n':>3s} {'fixed':>5s} {'broke':>5s} {'p':>5s}  trig  write%  nocall%")
    for c in have:
        rs = [rows[c][t] for t in common]
        fixed = [t for t in common if rows[c][t] > 0.5 >= base[t]]
        broke = [t for t in common if base[t] > 0.5 >= rows[c][t]]
        tr = wr = nc = 0
        for t in common:
            a, b, n = turn_stats(domain, t, c)
            tr, wr, nc = tr + a, wr + b, nc + n
        print(f"  {c:8s} {sum(r > 0.5 for r in rs) / len(rs):6.3f} {len(rs):3d} {len(fixed):5d} {len(broke):5d} "
              f"{mcnemar(len(fixed), len(broke)):5.2f}  {tr:4d}  {100 * wr / max(tr, 1):5.0f}  {100 * nc / max(tr, 1):5.0f}"
              + (f"   fixed {fixed} broke {broke}" if c != "detect" and (fixed or broke) else ""))
    fired = [t for t in common if pool.state((domain, t, "jlens")) != "skip"]
    print(f"  tasks where the trigger fired under detect: {len(fired)}/{len(common)}")


def main():
    print(time.strftime("%m-%d %H:%M"))
    progress()
    air = sorted({u[1] for u in pool.units() if u[0] == "airline"}, key=int)
    ret = [u[1] for u in pool.units() if u[0] == "retail" and u[2] == "detect"]
    results("airline", sorted(HELD, key=int), "airline held-out 26 (trigger/fits never saw these tasks; five-layer trigger v3)")
    results("airline", air, "airline all 50 (24 train tasks seen at turn level by trigger + fits)")
    results("retail", RT1, "retail tier1 = test split first 30 (airline trigger + vectors, zero-shot) [reward = DB only, NL assertions deferred]")
    results("retail", ret, "retail all 50 (test 40 + train 10) [reward = DB only, NL assertions deferred]")


if __name__ == "__main__":
    main()
