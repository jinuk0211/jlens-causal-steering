import json, sys
from pathlib import Path
sys.argv = ["oracle", "data/simulations/pilot"]
exec(open("/home/project-b/LJW/tau2-steer/reserve/qual/oracle.py").read().split("root = Path")[0])
SIM = Path("data/simulations/pilot/airline"); TEL = Path("data/jlens-telemetry/pilot/airline")
def load(c, t):
    s = json.loads((SIM / c / f"task_{t}" / "results.json").read_text())["simulations"][0]
    f = TEL / c / f"{t}-{s['id']}.jsonl"
    recs = sorted((json.loads(l) for l in f.open()), key=lambda r: r["turn_index"]) if f.is_file() else []
    return s, recs
for k in range(1, 9):
    for t in ("8", "16", "32"):
        out = []
        for c in ("cf_obs", "cf_eg"):
            s, recs = load(f"{c}_s{k}", t)
            v = label_episode(s, t)
            regs = []
            for r in recs:
                rw = ((r.get("intervention") or {}).get("rewrite") or {})
                if rw.get("regenerated"):
                    f1 = [x.get("name") for x in (rw.get("first") or {}).get("tool_calls") or []]
                    f2 = [x.get("name") for x in r.get("tool_calls") or []]
                    regs.append(f"t{r['turn_index']}:{f1}->{f2}")
            out.append((c, [(e.get("type"), e.get("turn")) for e in v], s["reward_info"]["reward"], regs))
        if any(o[1] for o in out) or any(o[3] for o in out):
            print(f"task {t} s{k}")
            for o in out: print("   ", o)
