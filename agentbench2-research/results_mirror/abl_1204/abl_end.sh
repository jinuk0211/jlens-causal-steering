#!/bin/bash
# 12-04 09:5x end of the GPU window: stop abl lane 1 (its E4B x0.7 rH1024 s1 dev replay stalled at 156/224 since 09:07) with its
# pb_replay and vLLM server (process tree by parent pid), stop every other abl lane, report what is left on GPUs 1-5.
B=/home/project-b/LJW/agentbench2
A=$B/abl
LG=$A/logs/lanes.log
touch $A/STOP2
tree() { local p=$1; echo $p; for c in $(ps -o pid= --ppid $p); do tree $c; done; }
for p in $(ps -eo pid=,args= | awk '$2 == "bash" && $3 == "abl_lane.sh" {print $1}'); do
  pids=$(tree $p | sort -rn | tr '\n' ' ')
  echo "lane $p tree: $pids"
  kill $pids 2> /dev/null
done
sleep 10
echo "$(date '+%F %T') end: abl lanes stopped at the 10:00 window (lane 1 E4B s0nm64gd70 rH1024 s1 dev stalled at 156/224, not DONE)" >> $LG
nvidia-smi --query-compute-apps=pid,gpu_uuid,used_memory --format=csv,noheader
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
