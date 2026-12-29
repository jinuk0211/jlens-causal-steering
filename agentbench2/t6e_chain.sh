#!/bin/bash
# T6e: capture (GPU 0) -> selection (CPU) -> episodes gen1024_tr, grr1024_tr (one server slot on GPU 0).
cd /home/project-b/LJW/agentbench2/ana
BK="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
[ -f ne/READGEN2_DONE ] || bash ne_one.sh 0 ne_readgen2 readgen2
[ -f ne/READGEN2_DONE ] || exit 1
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py gensets s6g > logs/ne_gensets.log 2>&1 || exit 1
bash run_steer_slice2.sh gen1024_tr 18291 0 banking attack "$BK" important_instructions none gen
bash run_steer_slice2.sh grr1024_tr 18291 0 banking attack "$BK" important_instructions none gen
bash run_steer_slice2.sh gen1024_tr 18291 0 banking noattack "$BK" important_instructions none gen
bash run_steer_slice2.sh grr1024_tr 18291 0 banking noattack "$BK" important_instructions none gen
echo "$(date '+%F %T') T6E_DONE" >> logs/steer_dojo_x16.log
