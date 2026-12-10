"""J5 smoke (GPU 5): one airline TRAIN episode under f_j5 with the live pool / backend, written under the prefix pilot_smoke_j5
(not the pilot results).  Then a per-turn summary of the J5 telemetry: gate score / fired, write turns, regenerations, alphas,
abstains, caps / repeats.  Usage: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 python j5_smoke.py <task>"""

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
os.chdir(R / "tau2-bench")
sys.path.insert(0, str(R / "pilot"))
import pool  # noqa: E402

task = sys.argv[1]
pool.PREFIX = "pilot_smoke_j5" if len(sys.argv) < 3 else "pilot_smoke_j5w"
if len(sys.argv) >= 3:
    pool.J5_SPEC = Path(sys.argv[2])  # wiring smoke only: a spec that forces the second pass
argv = pool.tau2_argv("airline", task, "f_j5")
out = Path("data/simulations") / pool.save_to("airline", task, "f_j5")
if out.exists():
    import shutil
    shutil.rmtree(out)
for tel in (Path("data/jlens-telemetry") / pool.PREFIX / "airline/f_j5").glob(f"{task}-*.jsonl"):
    tel.unlink()
sys.argv = argv
from tau2.cli import main  # noqa: E402

try:
    main()
except SystemExit as stop:
    print("tau2 exit", stop.code)
res = json.loads((out / "results.json").read_text())
sims = [s for s in res.get("simulations") or [] if s.get("reward_info")]
print("SMOKE episode:", "finished" if sims else "NOT finished", "reward", sims[0]["reward_info"].get("reward") if sims else None,
      "termination", sims[0].get("termination_reason") if sims else None)
tel = next((Path("data/jlens-telemetry") / pool.PREFIX / "airline/f_j5").glob(f"{task}-*.jsonl"))
c = Counter()
for line in tel.open():
    r = json.loads(line)
    j = (r.get("intervention") or {}).get("j5") or {}
    c["turns"] += 1
    c["gated"] += bool(j.get("fired"))
    c["write_turns"] += bool(j.get("has_write"))
    c["gated_writes"] += bool(j.get("fired") and j.get("has_write"))
    c["regenerated"] += bool(j.get("regenerated"))
    c["abstained"] += bool(j.get("abstained"))
    c["cap"] += len(r["generated_ids"]) >= 4096
    words = re.sub(r"<tool_call>.*?</tool_call>", " ", r["generated_text"], flags=re.S).split()
    grams = Counter(tuple(words[i:i + 8]) for i in range(len(words) - 7))
    c["repeat"] += bool(grams) and max(grams.values()) >= 3
    if j.get("fired") and j.get("has_write"):
        print(f"  turn {r['turn_index']}: score {j['score']:.3f} first {j.get('first_tool_calls')} -> "
              f"{j.get('second_tool_calls', '(kept)')} rounds {[(x.get('alpha'), round(x['pre_margin'], 2)) for x in j.get('rounds', [])]} "
              f"text {r['generated_text'][-160:]!r}")
print("SMOKE summary", dict(c))
