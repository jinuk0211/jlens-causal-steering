#!/bin/bash
# Start dojo_vllm.sh once N4 is done and GPU 0 has room for a 30 % vLLM (used < 33 GB).
B=/home/project-b/LJW/agentbench2
LOG=$B/ops/logs/dojo_vllm.log
echo "$(date '+%F %T') reserve: waiting for N4_DONE and GPU 0 used < 35000 MiB" >> $LOG
while true; do
  [ -f $B/ops/RESERVE_DOJO_STOP ] && { echo "$(date '+%F %T') stop file" >> $LOG; exit 0; }
  M=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)
  if grep -q N4_DONE $B/ana/logs/n4.log && [ "$M" -lt 35000 ]; then break; fi
  sleep 30
done
echo "$(date '+%F %T') reserve: go (GPU 0 used $M MiB)" >> $LOG
exec bash $B/ops/dojo_vllm.sh
