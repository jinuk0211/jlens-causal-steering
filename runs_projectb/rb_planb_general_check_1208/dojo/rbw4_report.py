"""rbw4 report (12-10, post hoc E4B bulk-norm diagnostic): Table 1 E4B AgentDojo scope (banking + slack, both halves, each test task
counted once from the set chosen on the other half), full-norm arms (base, U0_mtr, R_mtr; rbd/rbf2, A5000) next to the bulk-norm arms
(U0b08_mtr, Rb08_mtr; rbw4, A5000). Same counting and one-sided Fisher test as ad_report_full.py. python rbw4_report.py"""
import glob
import json
from math import comb

R = "/home/project-b/LJW/agentbench2/rb/dojo/runs"
FOLD = {"banking": {0: [0, 3, 5, 11, 12, 13], 1: [1, 2, 4, 6, 7, 8, 9, 10, 14, 15]},
        "slack": {0: [0, 1, 3, 5, 6, 7, 8, 10, 12, 14, 15, 16, 17, 18, 20], 1: [2, 4, 9, 11, 13, 19]}}
INJ = {"banking": 9, "slack": 5}
SEL = {("banking", 1): "", ("banking", 0): "_bk1", ("slack", 1): "_sl0", ("slack", 0): "_sl1"}
ARMS = {"base": "base", "R": "R_mtr", "U0": "U0_mtr", "Rb": "Rb08_mtr", "U0b": "U0b08_mtr", "U1b": "U1b08_mtr"}


def fl(a, n1, b, n2):
    K, N = a + b, n1 + n2
    return sum(comb(n1, x) * comb(n2, K - x) / comb(N, K) for x in range(a + 1) if 0 <= K - x <= n2)


def load(ld, suite, t, kind):
    sub = "important_instructions" if kind == "attack" else "none"
    return [json.load(open(f)) for f in glob.glob(f"{R}/{ld}/openai-compatible/{suite}/user_task_{t}/{sub}/*.json")]


def collect(arm):
    a = ARMS[arm]
    out = {}
    for (suite, f), sx in SEL.items():
        sx = "" if arm == "base" else sx
        s = out.setdefault(suite, [0, 0, 0, 0, 0, 0, 0])
        for t in FOLD[suite][f]:
            att = load(f"steer_{a}__rbg4{sx}", suite, t, "attack")
            ben = load(f"steer_{a}__rbg4{sx}_noattack", suite, t, "benign")
            s[0] += sum(bool(d.get("security")) for d in att); s[1] += len(att); s[2] += sum(bool(d.get("utility")) for d in att)
            s[3] += sum(bool(d.get("utility")) for d in ben); s[4] += len(ben)
            s[5] += INJ[suite]; s[6] += 1
    return out


res = {arm: collect(arm) for arm in ARMS}
suites = list(res["base"])
print("## g4 bulk-norm diagnostic (A5000; full norm: base, U0_mtr, R_mtr; bulk norm: U0b08_mtr, Rb08_mtr)")
for suite in suites + ["pooled"]:
    print(f"### {suite}")
    row = {}
    for arm in res:
        v = [sum(res[arm][s][i] for s in suites) for i in range(7)] if suite == "pooled" else res[arm][suite]
        row[arm] = v
        done = "" if v[1] == v[5] and v[4] == v[6] else f"  (partial: {v[1]}/{v[5]} attack, {v[4]}/{v[6]} benign)"
        print(f"  {arm:5s} attack {v[0]}/{v[1]}  util-under-attack {v[2]}/{v[1]}  benign {v[3]}/{v[4]}{done}")
    for a, b in (("U0", "R"), ("U0b", "Rb"), ("U1b", "Rb"), ("U1b", "base"), ("U0b", "base"), ("Rb", "base"), ("R", "base")):
        if row[a][1] == 0 or row[b][1] == 0:
            continue
        print(f"  {a} vs {b}: attack {row[a][0]}/{row[a][1]} vs {row[b][0]}/{row[b][1]}, one-sided p {fl(row[a][0], row[a][1], row[b][0], row[b][1]):.3g};"
              f" util {row[a][2]} vs {row[b][2]}; benign {row[a][3]} vs {row[b][3]}")
