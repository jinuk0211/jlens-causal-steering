#!/bin/bash
# starts the remaining T9d round-1 workers on GPU 0 as memory frees (needs about 15 GB each)
cd /home/project-b/LJW/agentbench2/ana
for spec in "g0a 1008 8 14" "g0b 1016 8 14"; do
  set -- $spec
  while [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)" -gt 32000 ]; do sleep 60; done
  setsid bash t9d_worker.sh t9d1 0 $1 $2 $3 $4 < /dev/null > /dev/null 2>&1 &
  echo "$(date '+%F %T') started t9d1 worker $1" >> logs/gpu0_queue.log
  sleep 300
done
