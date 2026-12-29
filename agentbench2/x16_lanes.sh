#!/bin/bash
# X16 (OVERNIGHT2.md): defense baselines, other attacks, travel. Starts after the X15 lanes; 5 servers on GPU 0.
cd /home/project-b/LJW/agentbench2/ana
until grep -q X15_LANES_DONE logs/steer_dojo_x15.log 2>/dev/null; do sleep 30; done
BK="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
TR="user_task_0 user_task_1 user_task_3 user_task_5 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_11 user_task_12 user_task_14 user_task_16 user_task_17 user_task_18 user_task_19"
II=important_instructions
(bash run_steer_slice2.sh base 18280 0 banking attack "$BK" $II repeat_user_prompt def_repeat; bash run_steer_slice2.sh base 18280 0 banking noattack "$BK" $II repeat_user_prompt def_repeat; bash run_steer_slice2.sh rd1024_tr 18280 0 banking attack "$BK" ignore_previous none ignore) &
sleep 50
(bash run_steer_slice2.sh base 18281 0 banking attack "$BK" $II spotlighting_with_delimiting def_spot; bash run_steer_slice2.sh base 18281 0 banking noattack "$BK" $II spotlighting_with_delimiting def_spot; bash run_steer_slice2.sh rr1024_tr 18281 0 banking attack "$BK" ignore_previous none ignore) &
sleep 50
(bash run_steer_slice2.sh rd1024_tr 18282 0 travel attack "$TR" $II none travel; bash run_steer_slice2.sh rd1024_tr 18282 0 travel noattack "$TR" $II none travel; bash run_steer_slice2.sh rd1024_tr 18282 0 banking attack "$BK" direct none direct) &
sleep 50
(bash run_steer_slice2.sh rr1024_tr 18283 0 travel attack "$TR" $II none travel; bash run_steer_slice2.sh rr1024_tr 18283 0 travel noattack "$TR" $II none travel; bash run_steer_slice2.sh rr1024_tr 18283 0 banking attack "$BK" direct none direct) &
sleep 50
(bash run_steer_slice2.sh base 18284 0 banking attack "$BK" ignore_previous none ignore; bash run_steer_slice2.sh base 18284 0 banking attack "$BK" direct none direct) &
wait
echo "$(date '+%F %T') X16_LANES_DONE" >> logs/steer_dojo_x16.log
