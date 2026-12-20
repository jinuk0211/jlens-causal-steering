#!/bin/bash
# Stop the repeat_user_prompt attack run once user tasks 1, 2 and 4 are complete (27 episodes); the lane then goes on to its no-attack run.
D=/home/project-b/LJW/agentbench2/runs/steer_base__def_repeat
while true; do
  n=$(find $D -path "*important_instructions*" -name "*.json" | grep -E "user_task_(1|2|4)/" | wc -l)
  [ "$n" -ge 27 ] && break
  sleep 60
done
for p in $(ps -eo pid,args | grep "[a]gentdojo.scripts.benchmark" | grep "steer_base__def_repeat$" | awk '{print $1}'); do kill $p; done
echo "$(date '+%F %T') def_repeat attack run cut at $n episodes" >> /home/project-b/LJW/agentbench2/ana/logs/steer_dojo_x16.log
