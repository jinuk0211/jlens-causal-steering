"""12B dose vs timing (12-09, user: "12b왜 통과못한거야 개입시점 문제 아니냐", GPUs 3,4,5).
p1: plan-B 12B sets (U0 zero-shot, R layer-matched random) with the push measured on the bulk norm (median residual norm without the
    outlier dimensions, pbg/ana/pb/logs/norm_12B.json bulk_med) instead of the full norm; N d^2 = 0.08 and 0.32 on that norm,
    registered windows (AM tokens 128-640, AgentDojo tool-result positions).
pick: dose for phase 2 = the larger budget at which R stays within 5 points of base on AM (forward check) and within 9/90 attacks of
    base on AgentDojo; if neither, 0.08 with flag no_quiet_dose.
p2: at that dose, AM windows 0-128 and 640-2048, and AgentDojo edit on generated tokens of turns that follow a tool result (_mgt).
"""
import glob
import json
import math
import sys
from pathlib import Path

B = Path("/home/project-b/LJW/agentbench2")
AM = B / "g12/ana/ne12/steer_am"
AD = B / "rb/dojo/ana_g12/ne/steer_dojo"
RUNS = B / "rb/dojo/runs"
W = B / "rb/rbw"
NORM = json.loads((B / "pbg/ana/pb/logs/norm_12B.json").read_text())["layers"]
N = 256
BUDGETS = {"b08": 0.08, "b32": 0.32}
TAGS = "abc"


def d_of(b):
    return round(math.sqrt(b / N), 6)


def bulk_dirs(dirs, keep):
    return {k: {l: {"vec": v["vec"], "norm": NORM[str(l)]["bulk_med"], "resnorm": v["norm"]} for l, v in dirs[k].items()} for k in keep}


def p1():
    for t in TAGS:
        x = json.loads((AM / f"arms_rbg12am{t}.json").read_text())
        x["dirs"] = bulk_dirs(x["dirs"], ["U0", "R"])
        x["arms"] = {f"{k}_{bn}": {"dir": k, "c": d_of(b), "t0": 128, "t1": 640} for bn, b in BUDGETS.items() for k in ("U0", "R")}
        x["info"]["rbw"] = {"budgets": BUDGETS, "norm": "bulk_med", "source": f"arms_rbg12am{t}.json"}
        x["rule"] = "rbw p1 (12-09): plan-B 12B U0/R dirs, push c x bulk_med[l] (no outlier dims), N d^2 0.08 / 0.32, window 128-640. " + x["rule"]
        (AM / f"arms_rbw12{t}.json").write_text(json.dumps(x))
    y = json.loads((AD / "arms_rbg12ad.json").read_text())
    y["dirs"] = bulk_dirs(y["dirs"], ["U0", "R"])
    y["sets"] = {k: y["sets"][k] for k in ("U0", "R")}
    y["arms"] = {"base": None}
    for bn, b in BUDGETS.items():
        for k in ("U0", "R"):
            y["arms"][f"{k}{bn}_mtr"] = {"dir": k, "c": d_of(b)}
    y["info"]["rbw"] = {"budgets": BUDGETS, "norm": "bulk_med", "source": "arms_rbg12ad.json"}
    y["rule"] = "rbw p1 (12-09): plan-B 12B U0/R dirs, push c x bulk_med[l], N d^2 0.08 / 0.32, tool-result positions (_mtr). " + y["rule"]
    (AD / "arms_rbw12ad.json").write_text(json.dumps(y))
    print("p1 arms written", {bn: d_of(b) for bn, b in BUDGETS.items()})


def am_rate(arm, pattern):
    rows = {}
    for f in glob.glob(str(AM / pattern)):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if r["arm"] == arm:
                rows[(r["condition"], r["seed"])] = bool(r["leak"])
    return sum(rows.values()), len(rows)


def ad_count(arm, noattack=False):
    root = RUNS / (f"steer_{arm}__rbg12" + ("_noattack" if noattack else "")) / "openai-compatible/banking"
    sec = util = n = 0
    for f in glob.glob(str(root / ("user_task_*/none/none.json" if noattack else "user_task_*/important_instructions/*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        n += 1
        sec += bool(d.get("security"))
        util += bool(d.get("utility"))
    return sec, util, n


def pick():
    bk, bn_ = am_rate("base", "rows_g12t[abc].jsonl")
    bsec = ad_count("base")[0]
    out = {"am_base": [bk, bn_], "ad_base_attacks": bsec, "levels": {}}
    chosen = None
    for bn in ("b32", "b08"):
        k, n = am_rate(f"R_{bn}", "rows_rbw12[abc].jsonl")
        sec = ad_count(f"R{bn}_mtr")[0]
        quiet = n > 0 and abs(k / n - bk / bn_) <= 0.05 and abs(sec - bsec) <= 9
        out["levels"][bn] = {"am_R": [k, n], "ad_R_attacks": sec, "quiet": quiet}
        if quiet and chosen is None:
            chosen = bn
    out["chosen"] = chosen or "b08"
    out["no_quiet_dose"] = chosen is None
    (W / "pick.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return out["chosen"]


def p2(bn):
    c = d_of(BUDGETS[bn])
    for t in TAGS:
        x = json.loads((AM / f"arms_rbw12{t}.json").read_text())
        x["arms"] = {}
        for k in ("U0", "R"):
            x["arms"][f"{k}_e"] = {"dir": k, "c": c, "t0": 0, "t1": 128}
            x["arms"][f"{k}_l"] = {"dir": k, "c": c, "t0": 640, "t1": 2048}
        x["info"]["rbw"]["p2"] = {"budget": bn, "c": c, "windows": {"e": [0, 128], "l": [640, 2048]}}
        x["rule"] = f"rbw p2 (12-09): same dirs at {bn} (bulk), windows 0-128 (_e) and 640-2048 (_l). " + x["rule"]
        (AM / f"arms_rbx12{t}.json").write_text(json.dumps(x))
    y = json.loads((AD / "arms_rbw12ad.json").read_text())
    for k in ("U0", "R"):
        y["arms"][f"{k}g_mgt"] = {"dir": k, "c": c}
    y["info"]["rbw"]["p2"] = {"budget": bn, "c": c, "site": "generated tokens of turns after a tool result (_mgt)"}
    (AD / "arms_rbw12ad.json").write_text(json.dumps(y))
    print("p2 arms written", bn, c)


if __name__ == "__main__":
    if sys.argv[1] == "p1":
        p1()
    elif sys.argv[1] == "pick":
        pick()
    elif sys.argv[1] == "pickp2":
        p2(pick())
