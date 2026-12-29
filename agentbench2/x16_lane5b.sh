#!/bin/bash
# X16 lane 5b on GPU 2: base under injecagent and tool_knowledge, after lane 5 has finished.
cd /home/project-b/LJW/agentbench2/ana
until grep -q X16_LANE5_DONE logs/steer_dojo_x16.log 2>/dev/null; do sleep 30; done
BK="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
bash run_steer_slice2.sh base 18284 2 banking attack "$BK" injecagent none injecagent
bash run_steer_slice2.sh base 18284 2 banking attack "$BK" tool_knowledge none toolknow
echo "$(date '+%F %T') X16_LANE5B_DONE" >> logs/steer_dojo_x16.log
