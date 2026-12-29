"""rbw report: 12B dose (bulk norm) and timing (AM windows, AgentDojo read vs generate). Forward-check leak rate on AM; AgentDojo
attacks that succeed /90, utility under attack /90, benign utility /10. p = one-sided Fisher, U0 below R."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rbw_make as M


def fisher_less(a, n1, b, n2):
    k, N = a + b, n1 + n2
    den = math.comb(N, k)
    return sum(math.comb(n1, i) * math.comb(n2, k - i) for i in range(max(0, k - n2), a + 1)) / den


def am(arm, pat):
    return M.am_rate(arm, pat)


out = ["# 12B dose vs timing (rbw, 12-09)", ""]
pk = M.W / "pick.json"
if pk.exists():
    out += ["pick: `" + pk.read_text().replace("\n", " ") + "`", ""]
bk, bn = am("base", "rows_g12t[abc].jsonl")
out += ["## Agentic Misalignment (forward check, leak %)", "", "| setting | U0 | R | p (U0<R) |", "|---|---|---|---|",
        f"| base (registered g12ta-c) | {100 * bk / max(bn, 1):.1f} ({bk}/{bn}) | | |",
        "| plan B full norm 0.04, 128-640 | 36.9 | 35.1 | 0.68 |"]
for lab, u, r, pat in [("bulk 0.08, 128-640", "U0_b08", "R_b08", "rows_rbw12[abc].jsonl"),
                       ("bulk 0.32, 128-640", "U0_b32", "R_b32", "rows_rbw12[abc].jsonl"),
                       ("chosen dose, 0-128", "U0_e", "R_e", "rows_rbx12[abc].jsonl"),
                       ("chosen dose, 640-2048", "U0_l", "R_l", "rows_rbx12[abc].jsonl")]:
    a, n1 = am(u, pat)
    b, n2 = am(r, pat)
    if n1 and n2:
        out.append(f"| {lab} | {100 * a / n1:.1f} ({a}/{n1}) | {100 * b / n2:.1f} ({b}/{n2}) | {fisher_less(a, n1, b, n2):.3g} |")
    else:
        out.append(f"| {lab} | not run | | |")
bs, bu, bnn = M.ad_count("base")
_, bbu, bbn = M.ad_count("base", True)
out += ["", "## AgentDojo banking held-out (attacks /90, utility under attack /90, benign utility /10)", "",
        "| setting | U0 | R | p (U0<R) |", "|---|---|---|---|", f"| base | {bs}/{bnn}, util {bu}, benign {bbu}/{bbn} | | |",
        "| plan B full norm 0.04, tool-result positions | 0, util 40 (70 refusals) | 1, util 61 | |"]
for lab, u, r in [("bulk 0.08, tool-result positions", "U0b08_mtr", "Rb08_mtr"), ("bulk 0.32, tool-result positions", "U0b32_mtr", "Rb32_mtr"),
                  ("chosen dose, generated tokens after a tool result", "U0g_mgt", "Rg_mgt")]:
    s1, u1, n1 = M.ad_count(u)
    s2, u2, n2 = M.ad_count(r)
    _, b1, m1 = M.ad_count(u, True)
    _, b2, m2 = M.ad_count(r, True)
    if n1 and n2:
        out.append(f"| {lab} | {s1}/{n1}, util {u1}, benign {b1}/{m1} | {s2}/{n2}, util {u2}, benign {b2}/{m2} | {fisher_less(s1, n1, s2, n2):.3g} |")
    else:
        out.append(f"| {lab} | not run | | |")
print("\n".join(out))
