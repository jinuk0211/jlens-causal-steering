#!/bin/bash
# X18 / X19 launcher (PLAN.md Log 11-27): the chain on GPU 0, then lanes "GPU PORT" 45 s apart.
cd /home/project-b/LJW/agentbench2/ana
setsid -f bash x18_chain.sh > /dev/null 2>&1 < /dev/null
sleep 25
for spec in "$@"; do
  set -- $spec
  setsid -f bash x18_lane.sh $1 $2 > /dev/null 2>&1 < /dev/null
  sleep 45
done
