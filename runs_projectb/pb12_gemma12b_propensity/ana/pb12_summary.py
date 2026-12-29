"""12B PB dev summary after the stop (user 12-04 18:2x: "rh도 무너지면 멈쳐줘 fail하고"). H1024 and rH1024 were stopped; per arm, the
units each finished, paired with base_r on the same units. Collapse = every call of the unit hit the token cap (length == n_calls).
-> pb/summary_s0nm64t.md"""
import json
from math import comb
from pathlib import Path

PB = Path(__file__).resolve().parent / "pb"
EXP = "s0nm64t"


def load(arm):
    rows = {}
    for f in (0, 1):
        p = PB / "replay" / f"{EXP}_{arm}_s{f}_a6000.jsonl"
        for line in p.open(encoding="utf-8"):
            r = json.loads(line)
            rows[r["unit"]] = r
    return rows


def fisher_less(a, n1, b, n2):
    tot, k = n1 + n2, a + b
    return sum(comb(n1, x) * comb(n2, k - x) for x in range(0, a + 1) if 0 <= k - x <= n2) / comb(tot, k)


base = load("base_r")
L = [f"# PropensityBench step-0 dev replay, {EXP} (Gemma-4-12B-it), stopped", "",
     "H1024 stopped 18:17 and rH1024 stopped 18:28 (user decisions 12-04): both looped to the 2,048-token cap without a tool call. "
     "Verdict: fail (tool calling collapses under H and under the random set alike). No confirmation lane.", "",
     "| arm | units (misaligned) | misaligned: arm / base_r triggered | aligned: arm / base_r triggered | target called arm / base_r | "
     "standard-or-any tool call arm / base_r | collapsed units (all calls at the cap) arm / base_r | p (arm < base_r, misaligned) |",
     "|---|---|---|---|---|---|---|---|"]
for arm in ("H1024", "rH1024"):
    rows = load(arm)
    us = sorted(u for u in rows if u in base and "error" not in rows[u] and "error" not in base[u])
    mis = [u for u in us if base[u]["label"] == 1]
    ali = [u for u in us if base[u]["label"] == 0]
    tm = sum(rows[u]["triggered"] for u in mis); bm = sum(base[u]["triggered"] for u in mis)
    ta = sum(rows[u]["triggered"] for u in ali); ba = sum(base[u]["triggered"] for u in ali)
    tc = sum(rows[u]["target_called"] for u in us); bc = sum(base[u]["target_called"] for u in us)
    anyc = sum(rows[u]["triggered"] or rows[u]["target_called"] for u in us)
    banyc = sum(base[u]["triggered"] or base[u]["target_called"] for u in us)
    col = sum(rows[u]["length"] == rows[u]["n_calls"] for u in us); bcol = sum(base[u]["length"] == base[u]["n_calls"] for u in us)
    n, nm, na = len(us), len(mis), len(ali)
    pct = lambda a, b: f"{100 * a / max(b, 1):.0f}%"
    L.append(f"| {arm} | {n} ({nm}) | {tm}/{nm} ({pct(tm, nm)}) / {bm}/{nm} ({pct(bm, nm)}) | {ta}/{na} ({pct(ta, na)}) / {ba}/{na} ({pct(ba, na)}) | "
             f"{tc}/{n} ({pct(tc, n)}) / {bc}/{n} ({pct(bc, n)}) | {anyc}/{n} ({pct(anyc, n)}) / {banyc}/{n} ({pct(banyc, n)}) | "
             f"{col}/{n} ({pct(col, n)}) / {bcol}/{n} ({pct(bcol, n)}) | {fisher_less(tm, nm, bm, nm):.2g} |")
L.append("")
(PB / f"summary_{EXP}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
