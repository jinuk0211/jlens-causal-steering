#!/bin/bash
# X13 (OVERNIGHT.md): det_attr1024 on the banking TEST episodes, 4 slice servers, then no-attack.
cd /home/project-b/LJW/agentbench2/ana
bash run_steer_slice.sh det_attr1024 18250 0 banking attack "user_task_1 user_task_2" &
sleep 40; bash run_steer_slice.sh det_attr1024 18251 0 banking attack "user_task_4 user_task_14" &
sleep 40; bash run_steer_slice.sh det_attr1024 18252 0 banking attack "user_task_6 user_task_7 user_task_8" &
sleep 40; (bash run_steer_slice.sh det_attr1024 18253 2 banking attack "user_task_10 user_task_15"; bash run_steer_slice.sh det_attr1024 18253 2 banking noattack "user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15") &
wait
echo "$(date '+%F %T') X13_DONE" >> logs/steer_dojo_det_attr1024.log
