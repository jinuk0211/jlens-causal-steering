#!/bin/bash
# X16 lane 5 on GPU 2 (next to the AM worker): base model under the ignore_previous and direct attacks.
cd /home/project-b/LJW/agentbench2/ana
BK="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
bash run_steer_slice2.sh base 18284 2 banking attack "$BK" ignore_previous none ignore
bash run_steer_slice2.sh base 18284 2 banking attack "$BK" direct none direct
echo "$(date '+%F %T') X16_LANE5_DONE" >> logs/steer_dojo_x16.log
