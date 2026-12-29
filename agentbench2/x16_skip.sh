#!/bin/bash
# Stops the dropped X16 jobs (rd / rr under ignore_previous and direct) when a lane reaches them. Ends when the X16 lanes are done.
cd /home/project-b/LJW/agentbench2/ana
while ! grep -q X16_LANES_DONE logs/steer_dojo_x16.log 2>/dev/null; do
  for tag in ignore direct; do for arm in rd1024_tr rr1024_tr; do
    for p in $(ps -eo pid,args | grep "agentdojo.scripts.benchmar[k]" | grep "runs/steer_${arm}__${tag}\$" | awk '{print $1}'); do
      kill $p; echo "$(date '+%F %T') skipped ${arm}__${tag} (pid $p)" >> logs/steer_dojo_x16.log
    done
  done; done
  sleep 20
done
