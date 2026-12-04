"""F-run paired analysis (read-only). Run from tau2-bench/. Writes reserve/qual/f_episodes.json and prints the summary.

Eval set = airline tasks outside TRAIN (TRAIN = airline tasks that have f_caa_s1 phase-S results) + retail.
Per method vs f_detect on the same tasks: fixed (detect 0 -> method 1), broken (1 -> 0), net, exact McNemar p.
Retail NL-assertion corrections are applied later on the PC from nl_verdicts.json (stored reward x nl verdict).
"""
import json
from math import comb
from pathlib import Path

ROOT = Path("data/simulations/pilot")
CONDS = ["f_detect", "f_caa_s0.5", "f_austeer_s10", "f_sadi_s10", "f_iti_s15", "f_cast_s0.25", "f_j5"]


def sims(dom, cond):
    out = {}
    for f in (ROOT / dom / cond).glob("task_*/results.json"):
        s = [x for x in json.loads(f.read_text()).get("simulations", []) if x.get("reward_info")]
        if s:
            out[f.parent.name.split("_", 1)[1]] = s[0]
    return out


train = set(sims("airline", "f_caa_s1"))
episodes, data = [], {}
for dom in ("airline", "retail"):
    for c in CONDS:
        d = sims(dom, c)
        if dom == "airline":
            d = {t: s for t, s in d.items() if t not in train}
        data[(dom, c)] = d
        for t, s in d.items():
            episodes.append({"condition": c, "domain": dom, "task_id": t, "sim_id": s.get("id"),
                             "reward": float(s["reward_info"].get("reward") or 0),
                             "termination": s.get("termination_reason"), "messages": len(s.get("messages", []))})
json.dump({"train_tasks": sorted(train, key=int), "episodes": episodes},
          open("/home/project-b/LJW/tau2-steer/reserve/qual/f_episodes.json", "w"), indent=1)


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


print(f"TRAIN airline tasks: {len(train)}")
for scope in ("airline", "retail", "both"):
    doms = ["airline", "retail"] if scope == "both" else [scope]
    print(f"== {scope} (eval)")
    for c in CONDS:
        fixed = broken = both_ok = n = succ = dsucc = 0
        for dom in doms:
            det, met = data[(dom, "f_detect")], data[(dom, c)]
            for t in set(det) & set(met):
                a = det[t]["reward_info"].get("reward") or 0
                b = met[t]["reward_info"].get("reward") or 0
                n += 1; succ += b >= 1; dsucc += a >= 1
                fixed += (a < 1 and b >= 1); broken += (a >= 1 and b < 1)
        print(f"   {c:15s} paired n {n:3d}  method {succ:3d}  detect {dsucc:3d}  fixed {fixed:2d} broken {broken:2d} "
              f"net {fixed - broken:+3d}  McNemar p {mcnemar(fixed, broken):.3f}")
