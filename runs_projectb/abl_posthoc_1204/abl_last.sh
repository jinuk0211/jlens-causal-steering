#!/bin/bash
# Last batch (12-04 08:5x, GPUs until 10:00).
# A3r: G12 AM at c x 0.5 on new seeds 20012-20017 (6 per condition), base arm included (tag g12r{a,b,c}) on GPUs 3, 4, 5.
# A2c: E4B dose x 0.7 dev (s0nm64gd70: H1024 and rH1024 seed 71, set folds 0/1) on the abl lanes 1, 2.
B=/home/project-b/LJW/agentbench2
A=$B/abl
LG=$A/logs/lanes.log
set -e
for p in 4088212 4088359; do
  if ps -o args= -p $p | grep -q '^bash abl_lane.sh [35] '; then
    [ -z "$(ps -o pid= --ppid $p | xargs -r ps -o args= -p | grep -v '^sleep')" ] || { echo "lane $p busy"; exit 1; }
    kill $p; echo "killed idle lane $p"
  fi
done
echo "$(date '+%F %T') last batch: lanes 3, 5 stopped (idle); G12 A3r on 3-5, E4B x0.7 on lanes 1-2" >> $LG
python3 - <<'PY'
import json
from pathlib import Path
S = Path("/home/project-b/LJW/agentbench2/g12/ana/ne12/steer_am")
for k in "abc":
    t = json.loads((S / f"arms_g12t{k}.json").read_text(encoding="utf-8"))
    h = json.loads((S / f"arms_g12h{k}.json").read_text(encoding="utf-8"))
    arms = {"base": None, **h["arms"]}
    out = S / f"arms_g12r{k}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    out.write_text(json.dumps(dict(t, arms=arms, seeds=6, seed_off=20012,
                                   note="post-hoc A3r (12-04): replication of A3 (c x 0.5) on new seeds 20012-20017, base arm included"),
                              ensure_ascii=False), encoding="utf-8")
    print(out.name, {a: (v or {}).get("c") for a, v in arms.items()})
PY
cd $B/pbg/ana
source $B/ops/env_ab.sh
/home/project-b/LJW/tau2-steer/.venv/bin/python $A/abl_arms.py dose 70
cd $A
flock q.lock sh -c 'printf "%s\n" "g pb s0nm64gd70 H1024 0 a6000" "g pb s0nm64gd70 rH1024 0 a6000" "g pb s0nm64gd70 H1024 1 a6000" "g pb s0nm64gd70 rH1024 1 a6000" >> q_a5000.txt'
grep -q "s0nm64gd70 a6000" abl_report.sh || echo "rep g pb s0nm64gd70 a6000" >> abl_report.sh
for x in "3 a" "4 b" "5 c"; do
  set -- $x
  (setsid nohup bash $B/g12/ana/g12am_job.sh $1 xtest g12r$2 > logs/g12r$2.out 2>&1 &)
done
sleep 5
tail -3 $B/g12/ana/logs/g12am_jobs.log
