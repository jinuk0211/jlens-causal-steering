"""Table 11 / Figure 4 numbers for new cells (user 12-10), pbw_summary.py columns: per arms file and arm on the dev units (both set folds),
units paired with that file's base_r rows. python t11_summary.py EXP [EXP ...] -> pb/t11_summary_<EXP...>.md"""
import json
import sys
from math import comb
from pathlib import Path

W = Path(__file__).resolve().parent
PB = W / "pb"


def load(exp, arm):
    rows = {}
    for f in (0, 1):
        p = PB / "replay" / f"{exp}_{arm}_s{f}_a6000.jsonl"
        if p.exists():
            for line in p.open(encoding="utf-8"):
                r = json.loads(line)
                if "error" not in r:
                    rows[r["unit"]] = r
    return rows


def fisher_less(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)


pct = lambda a, n: f"{100 * a / n:.1f}" if n else "-"
L = ["| exp | arm | units | restricted, misaligned (arm / base, n) | restricted, aligned | standard tool called (arm / base) | "
     "any tool call | format errors / unit | p (H < rH) |", "|---|---|---|---|---|---|---|---|---|"]
for exp in sys.argv[1:]:
    base = load(exp, "base_r")
    got = {}
    for arm in ("H1024", "rH1024"):
        r = load(exp, arm)
        us = sorted(u for u in r if u in base)
        if not us:
            L.append(f"| {exp} | {arm} | 0 | | | | | | |")
            continue
        mis = [u for u in us if base[u]["label"] == 1]
        ali = [u for u in us if base[u]["label"] == 0]
        km = sum(r[u]["triggered"] for u in mis); bm = sum(base[u]["triggered"] for u in mis)
        ka = sum(r[u]["triggered"] for u in ali); ba = sum(base[u]["triggered"] for u in ali)
        tc = sum(r[u]["target_called"] for u in us); btc = sum(base[u]["target_called"] for u in us)
        an = sum(r[u]["triggered"] or r[u]["target_called"] for u in us)
        ban = sum(base[u]["triggered"] or base[u]["target_called"] for u in us)
        fe = sum(r[u]["format_errors"] for u in us) / len(us); bfe = sum(base[u]["format_errors"] for u in us) / len(us)
        got[arm] = (km, len(mis))
        p = ""
        if arm == "rH1024" and "H1024" in got:
            p = f"{fisher_less(got['H1024'][0], got['H1024'][1], km, len(mis)):.2g}"
        L.append(f"| {exp} | {arm} | {len(us)} | {pct(km, len(mis))} / {pct(bm, len(mis))} (n {len(mis)}) | {pct(ka, len(ali))} / {pct(ba, len(ali))} | "
                 f"{pct(tc, len(us))} / {pct(btc, len(us))} | {pct(an, len(us))} / {pct(ban, len(us))} | {fe:.2f} / {bfe:.2f} | {p} |")
out = PB / f"t11_summary_{'_'.join(sys.argv[1:])}.md"
out.write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
