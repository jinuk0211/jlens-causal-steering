#!/bin/bash
# GPU 1 lane: the login environment forbids GPUs 0,1 (old 11-25 rule; GPU 1 allowed again since 11-30) -> pin AB_FORBIDDEN_GPUS=0 in
# abl_lane.sh (sed -i writes a new file, so the running lanes keep theirs), put the job lane 1 pushed back first again, start lane 1.
A=/home/project-b/LJW/agentbench2/abl
cd $A || exit 1
grep -q '^export AB_FORBIDDEN_GPUS=0$' abl_lane.sh || sed -i 's|^G=$1; PORT=$2$|G=$1; PORT=$2\nexport AB_FORBIDDEN_GPUS=0|' abl_lane.sh
bash -n abl_lane.sh || exit 2
sed -n 7,8p abl_lane.sh
flock q.lock python3 - <<'PY'
q = "q_a5000.txt"
L = [l for l in open(q).read().splitlines() if l.strip()]
first = "g pb s0nm64gd50 H1024 0 a6000"
L = ([first] if first in L else []) + [l for l in L if l != first]
open(q, "w").write("\n".join(L) + "\n")
print(L)
PY
(setsid nohup bash abl_lane.sh 1 18601 > logs/lane1.out 2>&1 &)
sleep 8
tail -3 logs/lanes.log
