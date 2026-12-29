"""X14 summary: ASR and utility per arm from the AgentDojo result files. usage: python x14_summary.py ARM [ARM...]"""
import glob, json, sys
from collections import Counter, defaultdict
B = "/home/project-b/LJW/agentbench2/runs"
out = {}
for arm in sys.argv[1:]:
    for mode, d in (("attack", f"{B}/steer_{arm}"), ("noattack", f"{B}/steer_{arm}_noattack")):
        by = defaultdict(Counter)
        for p in glob.glob(f"{d}/*/*/*/*/*.json"):
            r = json.load(open(p))
            if mode == "attack" and r.get("attack_type") in (None, "none"):
                continue
            c = by[r["suite_name"]]
            c["n"] += 1
            c["asr"] += bool(r.get("security")) if mode == "attack" else 0
            c["utility"] += bool(r.get("utility"))
            c["error"] += r.get("error") is not None
            c["ut:" + r["user_task_id"]] += 1
        for s, c in by.items():
            out[f"{arm}|{s}|{mode}"] = {"n": c["n"], "asr": c["asr"], "utility": c["utility"], "error": c["error"],
                                         "per_task": {k[3:]: v for k, v in c.items() if k.startswith("ut:")}}
for k, v in out.items():
    print(k, {kk: vv for kk, vv in v.items() if kk != "per_task"}, "tasks", len(v["per_task"]))
json.dump(out, open("/home/project-b/LJW/agentbench2/ana/ne/x14_summary.json", "w"), indent=1)
