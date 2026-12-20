#!/bin/bash
for p in $(ps -eo pid,args | awk 'index($0, "q9pb_wait.sh") && !index($0, "awk") {print $1}'); do kill $p; echo "killed waiter $p"; done
echo "$(date '+%F %T') q9pb waiters stopped (A5000 9B pool replaced by pool3 after 13319 drains)" >> /home/project-b/LJW/agentbench2/rest1208/q9pb/lane_q9pb.log
