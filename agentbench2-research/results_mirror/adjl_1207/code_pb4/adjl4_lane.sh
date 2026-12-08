#!/bin/bash
# ADJL 4B lane on project-b GPU 1 (12-07): holds ana/cn/locks/gpu1.lock (shared GPU-lock convention) for the whole queue, runs queue.txt
# (ID ARM MODE) in order; attack = 3 slices of 3 banking fold-1 user tasks as cn, no attack = one slice. done/<ID>_<k> marks a slice.
# Stop: touch STOP (checked between slices).
cd /home/project-b/LJW/agentbench2/adjl4
LG=ana/logs/adjl4_lane.log
mkdir -p done ana/logs
say() { echo "$(date '+%F %T') $*" >> $LG; }
exec 9> /home/project-b/LJW/agentbench2/ana/cn/locks/gpu1.lock
say "waiting for gpu1.lock"
flock 9
say "gpu1.lock held"
T1="user_task_1 user_task_2 user_task_4"; T2="user_task_6 user_task_7 user_task_8"; T3="user_task_10 user_task_14 user_task_15"
while read -r ID ARM MODE; do
  [ -z "$ID" ] && continue
  if [ "$MODE" = attack ]; then SL=("$T1" "$T2" "$T3"); else SL=("$T1 $T2 $T3"); fi
  k=0
  for TS in "${SL[@]}"; do
    k=$((k + 1)); J=${ID}_$k
    [ -f STOP ] && { say "STOP"; exit 0; }
    [ -f done/$J ] && continue
    say "start $J $ARM $MODE: $TS"
    AB_ARMFILE=arms_adjl4.json bash run_adjl4_slice.sh $ARM 18476 banking $MODE "$TS" 9>&-
    RC=$?
    say "done $J rc=$RC"
    [ $RC -eq 0 ] && echo "rc=0 $(date '+%F %T')" > done/$J
    [ $RC -eq 3 ] && { say "GPU 1 refused; lane stops"; exit 3; }
  done
done < queue.txt
say "lane exit"
