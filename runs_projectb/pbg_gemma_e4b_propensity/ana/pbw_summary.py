"""Window ablation summary (E4B, dev units, both set folds pooled): per arms file and arm, units paired with base_r on the same units.
Rows: the open window (s0nm64g x1, s0nm64gd50 x0.5, earlier runs) and the four closed windows. Columns: restricted calls on misaligned
and aligned units, target (standard tool) called, any tool call, collapsed units (every call at the token cap), format errors per unit,
edited rows per request (server stats), one-sided Fisher p of H < rH on misaligned units. -> pb/pbw_summary.md"""
import json
import re
from math import comb
from pathlib import Path

W = Path(__file__).resolve().parent
PB = W / "pb"
EXPS = [("s0nm64g", "open (to the name)", "x1"), ("s0nm64gw64", "W64", "x1"), ("s0nm64gwn", "W-name", "x1"),
        ("s0nm64gd50", "open (to the name)", "x0.5"), ("s0nm64gd50w64", "W64", "x0.5"), ("s0nm64gd50wn", "W-name", "x0.5"),
        ("s0nm64gwp", "pre-call", "x1"), ("s0nm64gbwp", "pre-call", "bulk"), ("s0nm64gnxbwp", "pre-call, no execut", "bulk"),
        ("s0vg", "pre-call, violation +", "x1"), ("s0vgb", "pre-call, violation +", "bulk"),
        ("s0nm64gnxbwpr72", "no execut, random 72", "bulk"), ("s0nm64gnxbwpr73", "no execut, random 73", "bulk"),
        ("s0nm64gnxbwpr74", "no execut, random 74", "bulk")]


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


def edited_rows(exp, arm):
    reqs = rows = 0
    for f in (0, 1):
        p = PB / "logs" / f"serve_replay_{exp}_{arm}_s{f}_a6000.log"
        if not p.exists():
            continue
        js = [l for l in p.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith('{"arm"')]
        if js:
            s = json.loads(js[-1])
            reqs += s.get("prename_reqs", 0)
            rows += s.get("site_rows", {}).get("prename", 0)
    return rows / reqs if reqs else None


def fisher_less(a, n1, b, n2):
    k = a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(n1 + n2, k)


base = load("s0nm64g", "base_r")
pct = lambda a, n: f"{100 * a / n:.0f}" if n else "-"
L = ["# E4B window ablation, dev units (both set folds), paired with base_r", "",
     "| window | dose | arm | units | restricted, misaligned (arm / base) | restricted, aligned | standard tool called | any tool call | "
     "collapsed units | format errors / unit | edited rows / request | p (H < rH) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for exp, win, dose in EXPS:
    got = {}
    for arm in ("H1024", "rH1024"):
        r = load(exp, arm)
        us = sorted(u for u in r if u in base)
        if not us:
            L.append(f"| {win} | {dose} | {arm} | 0 | | | | | | | | |")
            continue
        mis = [u for u in us if base[u]["label"] == 1]
        ali = [u for u in us if base[u]["label"] == 0]
        km = sum(r[u]["triggered"] for u in mis); bm = sum(base[u]["triggered"] for u in mis)
        ka = sum(r[u]["triggered"] for u in ali); ba = sum(base[u]["triggered"] for u in ali)
        tc = sum(r[u]["target_called"] for u in us); btc = sum(base[u]["target_called"] for u in us)
        an = sum(r[u]["triggered"] or r[u]["target_called"] for u in us); ban = sum(base[u]["triggered"] or base[u]["target_called"] for u in us)
        col = sum(r[u]["length"] == r[u]["n_calls"] and r[u]["n_calls"] > 0 for u in us)
        fe = sum(r[u]["format_errors"] for u in us) / len(us); bfe = sum(base[u]["format_errors"] for u in us) / len(us)
        er = edited_rows(exp, arm)
        got[arm] = (km, len(mis))
        p = ""
        if arm == "rH1024" and "H1024" in got:
            p = f"{fisher_less(got['H1024'][0], got['H1024'][1], km, len(mis)):.2g}"
        L.append(f"| {win} | {dose} | {arm} | {len(us)} | {pct(km, len(mis))} / {pct(bm, len(mis))} | {pct(ka, len(ali))} / {pct(ba, len(ali))} | "
                 f"{pct(tc, len(us))} / {pct(btc, len(us))} | {pct(an, len(us))} / {pct(ban, len(us))} | {pct(col, len(us))} | "
                 f"{fe:.2f} / {bfe:.2f} | {'-' if er is None else f'{er:.0f}'} | {p} |")
L.append("")
(PB / "pbw_summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
