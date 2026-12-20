#!/bin/bash
# Post-hoc A3b (12-04 07:5x): G12 AM test at c x 0.25 (tag g12q{a,b,c}), same as A3 otherwise; GPUs 3, 4, 5.
B=/home/project-b/LJW/agentbench2
S=$B/g12/ana/ne12/steer_am
set -e
python3 - <<'PY'
import json
from pathlib import Path
S = Path("/home/project-b/LJW/agentbench2/g12/ana/ne12/steer_am")
for k in "abc":
    src = json.loads((S / f"arms_g12t{k}.json").read_text(encoding="utf-8"))
    arms = {a: dict(v, c=v["c"] * 0.25) for a, v in src["arms"].items() if v is not None}
    out = S / f"arms_g12q{k}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    out.write_text(json.dumps(dict(src, arms=arms, note="post-hoc ablation A3b (12-04): c x 0.25, base arm reused from g12t"), ensure_ascii=False),
                   encoding="utf-8")
    print(out.name, {a: v["c"] for a, v in arms.items()})
p = Path("/home/project-b/LJW/agentbench2/g12/ana/g12am_job.sh")
s = p.read_text()
if "xtest)" not in s:
    old = '  *) say "unknown step"; RC=2 ;;'
    s = s.replace(old, '  xtest)  # post-hoc (12-04): amwin on arms_<TAG>.json\n'
                       '    G12_RBS="${G12_RBS:-24 16 8}" oom_loop $S/$1_DONE logs/g12am_xtest_$1.log $PYX -u ab_ne.py amwin $1; RC=$? ;;\n' + old)
    p.write_text(s)
print("xtest ok")
PY
bash -n $B/g12/ana/g12am_job.sh
cd $B/abl
for x in "3 a" "4 b" "5 c"; do
  set -- $x
  (setsid nohup bash $B/g12/ana/g12am_job.sh $1 xtest g12q$2 > logs/g12q$2.out 2>&1 &)
done
sleep 5
tail -4 $B/g12/ana/logs/g12am_jobs.log
