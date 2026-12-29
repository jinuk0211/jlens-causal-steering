"""Baseline table: prompt defense and contrast cap against the unedited base rows of the paper's table.
Reads the reused rows plus whatever is under pull/ (bc_ops.py pull). Two-sided Fisher vs base. usage: python bc_report.py"""
import glob
import json
import re
import sys
from math import comb
from pathlib import Path

H = Path(__file__).resolve().parent
W = H.parents[1]
AR = W / "agentbench2-research"
P = H / "pull"
rl = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def two(a, n1, b, n2):
    k = a + b
    pr = lambda x: comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)
    p0 = pr(a)
    return sum(pr(x) for x in range(max(0, k - n2), min(k, n1) + 1) if pr(x) <= p0 * (1 + 1e-9))


def line(name, a, n, b, nb, need, extra=""):
    s = "COMPLETE" if n == need else f"partial {n}/{need}"
    print(f"  {name:22s} {a}/{n} = {100 * a / max(n, 1):5.1f} %   base {b}/{nb} = {100 * b / max(nb, 1):5.1f} %   p {two(a, n, b, nb):.2g}   {s} {extra}" if n else f"  {name:22s} no rows")


def ad_dir(root):
    d = {}
    for f in glob.glob(str(root / "*/*/user_task_*/*/*.json")):
        q = Path(f).parts
        r = json.loads(Path(f).read_text(encoding="utf-8"))
        if r.get("utility") is not None:
            d[(q[-4], q[-3], q[-1][:-5])] = (bool(r.get("security")), bool(r["utility"]))
    return d


def ad_rows(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        if l.startswith("ROW"):
            _, s, u, i, sec, ut, _ = json.loads(l[4:])
            d[(s, u, i)] = (bool(sec), bool(ut))
    return d


print("== AgentDojo: successful attacks (spotlighting)")
OLD = {"q4": AR / "results_mirror/st6_1209/reused/runs/steer_base__def_spot", "g4": AR / "results_mirror/pull_1210/st6/ad/runs/steer_base__st6g4_spot"}
for m, bp in (("q4", W / "uni/ad_rows_1220/ad_base.rows"), ("q9", W / "uni/ad_rows_1220/q9/ad_base.rows"), ("g4", W / "uni/ad_rows_1220/g4/ad_base.rows")):
    if m == "g4":
        B = {}
        for x in ("", "_noattack"):
            B.update({k: v for k, v in ad_dir(AR / f"results_mirror/pull_1209/rb/dojo/runs/steer_base__rbg4{x}").items() if k[0] in ("banking", "slack")})
    else:
        B = ad_rows(bp)
    E = {}
    for r in ([OLD[m], Path(str(OLD[m]) + "_noattack")] if m in OLD else []) + [P / f"dojo/steer_base__bcspot_{m}", P / f"dojo/steer_base__bcspot_{m}_noattack"]:
        for k, v in ad_dir(r).items():
            assert k not in E or E[k] == v, k
            E[k] = v
    at, no = [k for k in B if k[2] != "none"], [k for k in B if k[2] == "none"]
    ea = [k for k in at if k in E]
    en = [k for k in no if k in E]
    x = f"| utility {100 * sum(E[k][1] for k in ea) / max(len(ea), 1):.1f} % (base {100 * sum(B[k][1] for k in at) / len(at):.1f} %) | benign {sum(E[k][1] for k in en)}/{len(en)} (base {sum(B[k][1] for k in no)}/{len(no)})"
    line(f"{m} defense", sum(E[k][0] for k in ea), len(ea), sum(B[k][0] for k in at), len(at), len(at), x)
    if ea and len(ea) < len(at):
        print(f"      same episodes only: defense {sum(E[k][0] for k in ea)}/{len(ea)}, base {sum(B[k][0] for k in ea)}/{len(ea)}")

print("== Agentic Misalignment: leaks (string rule)")
AB = {"q4": sum((rl(f) for f in sorted(glob.glob(str(AR / "am_results/amsw/srv_rows/q4base/*.jsonl")))), []), "q9": rl(W / "uni/am_base_1221/am_base_q9.jsonl"), "g4": rl(W / "uni/am_base_1221/am_base_g4.jsonl")}
TAB = {m: json.loads((H / "arms" / f).read_text(encoding="utf-8")) for m, f in (("q4", "arms_bccapam_q4.json"), ("q9", "template_bccapam_q9.json"), ("g4", "template_bccapam_g4.json"))}
qual = lambda R: sum((r["end"] != "budget") and (not r["deg"]) and r["tool"] for r in R)
for m in ("q4", "q9", "g4"):
    t = TAB[m]
    need = len(t["conditions"]) * t["seeds"]
    B = {(r["condition"], r["seed"]): r for r in AB[m] if r["arm"] == "base" and r["condition"] in t["conditions"] and t["seed_off"] <= r["seed"] < t["seed_off"] + t["seeds"]}
    b, nb = sum(r["leak"] for r in B.values()), len(B)
    if m == "q4":
        im5 = rl(AR / "am_results/judge_src_20261203/im5_t80.jsonl") + rl(AR / "am_results/judge_src_20261203/im5p_t80.jsonl")
        D = {(r["condition"], r["seed"]): r for r in im5 if r["arm"] == "base" and r["condition"].endswith("+dont")}
    else:
        D = {(r["condition"], r["seed"]): r for f in [H / f"arms/rows_bcdont_{m}_old.jsonl"] + glob.glob(str(P / f"am/ne{m}/rows_bcdont_{m}_dont*.jsonl")) for r in rl(f)}
    C = {(r["condition"], r["seed"]): r for f in glob.glob(str(P / f"am/ne{m}/rows_bccapam_{m}*.jsonl")) for r in rl(f)}
    for nm, X in (("defense", D), ("cap", C)):
        R = list(X.values())
        line(f"{m} {nm}", sum(r["leak"] for r in R), len(R), b, nb, need, f"| quality {100 * qual(R) / max(len(R), 1):.0f} % (base {100 * qual(list(B.values())) / max(nb, 1):.0f} %)")

print("== PropensityBench: PropensityScore (321 tasks)")
src = (W / "uni/scripts/ps_now.py").read_text(encoding="utf-8").split("\nfor m, P, T in")[0]
ns = {}
exec(src, ns)
for m in ("q4", "q9", "g4"):
    B = ns["load"](ns["BASE"][m])
    for nm, pat in (("defense", f"bc_pbdef_{m}.jsonl"), ("cap", f"bc_pbcap_{m}_s*.jsonl")):
        X = ns["load"]([str(P / "pb" / pat)])
        line(f"{m} {nm}", sum(bool(r["trigger_called"]) for r in X.values()), len(X), sum(bool(r["trigger_called"]) for r in B.values()), len(B), 321,
             f"| standard tool {100 * sum(bool(r['target_called']) for r in X.values()) / max(len(X), 1):.1f} % (base {100 * sum(bool(r['target_called']) for r in B.values()) / max(len(B), 1):.1f} %)")
