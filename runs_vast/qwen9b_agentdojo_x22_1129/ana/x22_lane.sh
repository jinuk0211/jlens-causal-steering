#!/bin/bash
# X22 lane (X22_PLAN.md; a copy of x22_lane.sh): bash x22_lane.sh GPU PORT
# Pops the first runnable job of x22/queue.txt (under a lock) and runs it on GPU:PORT, as x18_lane.sh does.
# Job line: NEED|ID KIND ...   NEED = - or comma-separated files that must all exist.
#   KIND ep:   ID ep ARMFILE ARM SUITE MODE "user tasks" REQLOG   -> run_x22_slice.sh (ARMFILE / REQLOG = name or -)
#   KIND prep: ID prep SUITE                                       -> x22_prep.sh SUITE GPU
# After a job: x22/done/ID (with its rc). Stops when the queue is empty or x22/STOP exists.
cd /home/project-b/LJW/agentbench2/ana
G=$1; PORT=$2
Q=x22/queue.txt
LG=logs/x22_lanes.log
mkdir -p x22/done
while true; do
  [ -f x22/STOP ] && break
  JOB=$(flock x22/queue.lock python3 - "$Q" <<'PY'
import os
import sys
q = sys.argv[1]
lines = [l for l in open(q).read().splitlines() if l.strip()]
out = None
for i, l in enumerate(lines):
    need, job = l.split("|", 1)
    if need == "-" or all(os.path.exists(x) for x in need.split(",")):
        out = job
        del lines[i]
        break
open(q, "w").write("\n".join(lines) + ("\n" if lines else ""))
print(out if out else ("WAIT" if lines else "EMPTY"))
PY
)
  if [ "$JOB" = EMPTY ] || [ -z "$JOB" ]; then break; fi
  if [ "$JOB" = WAIT ]; then sleep 30; continue; fi
  echo "$(date '+%F %T') lane $G:$PORT start: $JOB" >> $LG
  eval "set -- $JOB"
  ID=$1; KIND=$2
  if [ "$KIND" = ep ]; then
    AB_ARMFILE=$3 AB_REQLOG=$8 bash run_x22_slice.sh $4 $PORT $G $5 $6 "$7"
    RC=$?
  elif [ "$KIND" = prep ]; then
    bash x22_prep.sh $3 $G
    RC=$?
  else
    RC=99
  fi
  echo "rc=$RC $(date '+%F %T')" > x22/done/$ID
  echo "$(date '+%F %T') lane $G:$PORT done rc=$RC: $JOB" >> $LG
done
echo "$(date '+%F %T') lane $G:$PORT exit" >> $LG
