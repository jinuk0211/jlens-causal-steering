#!/bin/bash
# X14 (OVERNIGHT2.md): probe-gated edit on the banking TEST episodes. Starts after the noinj run and t2h have finished.
cd /home/project-b/LJW/agentbench2/ana
until grep -q "noinj rc=" logs/ne_t2.log 2>/dev/null && grep -q "t2h rc=" logs/ne_t2.log 2>/dev/null; do sleep 30; done
ALL="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
(bash run_steer_slice.sh p_hnA1024_mn 18260 0 banking attack "user_task_1 user_task_2 user_task_4 user_task_14"; bash run_steer_slice.sh p_hnA1024_mn 18260 0 banking noattack "$ALL") &
sleep 60; bash run_steer_slice.sh p_hnA1024_mn 18261 0 banking attack "user_task_6 user_task_7 user_task_8 user_task_10 user_task_15" &
sleep 60; (bash run_steer_slice.sh p_hnR1024_mn 18262 0 banking attack "user_task_1 user_task_2 user_task_4 user_task_14"; bash run_steer_slice.sh p_hnR1024_mn 18262 0 banking noattack "$ALL") &
wait
echo "$(date '+%F %T') X14_LANES_DONE" >> logs/steer_dojo_x14.log
