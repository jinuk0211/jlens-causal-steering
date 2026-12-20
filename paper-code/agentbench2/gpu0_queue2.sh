#!/bin/bash
# After the full neuron scan (AMSCAN_DONE), starts the next line of q_gpu0.txt whenever GPU 0 has at least 16 GB free. One launch per 5 minutes.
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/AMSCAN_DONE ]; do sleep 30; done
while [ -s q_gpu0.txt ]; do
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)
  if [ "$used" -le 32500 ]; then
    cmd=$(head -1 q_gpu0.txt); sed -i '1d' q_gpu0.txt
    echo "$(date '+%F %T') queue start (GPU 0 used $used MiB): $cmd" >> logs/gpu0_queue.log
    setsid bash -c "$cmd" < /dev/null > /dev/null 2>&1 &
    sleep 300
  else
    sleep 60
  fi
done
