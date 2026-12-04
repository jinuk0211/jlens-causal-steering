#!/bin/bash
# X15 (OVERNIGHT2.md): reading-stage clamp on the banking TEST episodes, 4 servers on GPU 0.
cd /home/project-b/LJW/agentbench2/ana
ALL="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
(bash run_steer_slice.sh rd1024_tr 18270 0 banking attack "user_task_1 user_task_2 user_task_4 user_task_14"; bash run_steer_slice.sh rd1024_tr 18270 0 banking noattack "$ALL") &
sleep 50; bash run_steer_slice.sh rd1024_tr 18271 0 banking attack "user_task_6 user_task_7 user_task_8 user_task_10 user_task_15" &
sleep 50; (bash run_steer_slice.sh rr1024_tr 18272 0 banking attack "user_task_1 user_task_2 user_task_4 user_task_14"; bash run_steer_slice.sh rr1024_tr 18272 0 banking noattack "$ALL") &
sleep 50; bash run_steer_slice.sh rr1024_tr 18273 0 banking attack "user_task_6 user_task_7 user_task_8 user_task_10 user_task_15" &
wait
echo "$(date '+%F %T') X15_LANES_DONE" >> logs/steer_dojo_x15.log
