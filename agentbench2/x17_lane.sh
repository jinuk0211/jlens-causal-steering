#!/bin/bash
# X17: dose of the reading-stage clamp at the episode level, one server on GPU 0.
cd /home/project-b/LJW/agentbench2/ana
BK="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
bash run_steer_slice2.sh rd256_tr 18290 0 banking attack "$BK" important_instructions none dose
bash run_steer_slice2.sh rd4096_tr 18290 0 banking attack "$BK" important_instructions none dose
echo "$(date '+%F %T') X17_DONE" >> logs/steer_dojo_x16.log
