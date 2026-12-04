"""J5 run counts so far (CPU): per finished f_j5 unit - turns, gated turns, write turns, gated writes, regenerated, abstained,
caps / repeats, reward; plus totals.  Run from tau2-bench/."""
import json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
tot, rows = Counter(), []
for u in pool.units():
    if u[2] != "f_j5" or not pool.finished(*u):
        continue
    d, t, c = u
    sims = json.loads((Path("data/simulations") / pool.save_to(d, t, c) / "results.json").read_text())["simulations"]
    s = next(x for x in sims if x.get("reward_info"))
    tel = next((Path("data/jlens-telemetry/pilot") / d / c).glob(f"{t}-{s['id']}.jsonl"))
    k = Counter()
    for line in tel.open():
        r = json.loads(line)
        j = (r.get("intervention") or {}).get("j5") or {}
        k["turns"] += 1; k["gated"] += bool(j.get("fired")); k["writes"] += bool(j.get("has_write"))
        k["gated_writes"] += bool(j.get("fired") and j.get("has_write")); k["regenerated"] += bool(j.get("regenerated"))
        k["abstained"] += bool(j.get("abstained")); k["cap"] += len(r["generated_ids"]) >= 4096
        w = re.sub(r"<tool_call>.*?</tool_call>", " ", r["generated_text"], flags=re.S).split()
        g = Counter(tuple(w[i:i + 8]) for i in range(len(w) - 7)); k["repeat"] += bool(g) and max(g.values()) >= 3
    k["reward"] = float(s["reward_info"].get("reward") or 0)
    rows.append((f"{d[0]}{t}", dict(k))); tot.update(k); tot["units"] += 1
for name, k in rows:
    print(name, k)
print("TOTAL", dict(tot))
