#!/bin/bash
# ADJL lane on the vast 2080 Ti: runs the jobs of queue.txt in order, one at a time; done/<ID> marks a finished job (rerun-safe:
# AgentDojo skips episodes that already have a result file). Job line: ID ARM MODE. Stop: touch STOP.
cd /workspace/adjl
T="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_14 user_task_15"
LG=ana/logs/adjl_lane.log
mkdir -p done
echo "$(date '+%F %T') lane start" >> $LG
while read -r ID ARM MODE; do
  [ -z "$ID" ] && continue
  [ -f STOP ] && { echo "$(date '+%F %T') STOP" >> $LG; break; }
  [ -f done/$ID ] && continue
  echo "$(date '+%F %T') start $ID $ARM $MODE" >> $LG
  AB_ARMFILE=arms_adjl9.json bash run_adjl_slice.sh $ARM 18470 banking $MODE "$T"
  RC=$?
  echo "$(date '+%F %T') done $ID rc=$RC" >> $LG
  [ $RC -eq 0 ] && echo "rc=0 $(date '+%F %T')" > done/$ID
  [ $RC -eq 3 ] && { echo "$(date '+%F %T') GPU busy, lane stops" >> $LG; break; }
done < queue.txt
echo "$(date '+%F %T') lane exit" >> $LG
