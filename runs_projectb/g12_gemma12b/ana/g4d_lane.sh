#!/bin/bash
# G12 lane (copy of the G4D2 lane; KIND am added: ID am STEP ARGS -> g12am_job.sh GPU STEP ARGS). G4D lane (G4D_PLAN.md; a copy of g4d_lane.sh): bash g4d_lane.sh GPU PORT
# Pops the first runnable job of g4d/queue.txt (under a lock) and runs it on GPU:PORT, as x18_lane.sh does.
# Job line: NEED|ID KIND ...   NEED = - or comma-separated files that must all exist.
#   KIND ep:   ID ep ARMFILE ARM SUITE MODE "user tasks" REQLOG   -> run_g4d_slice.sh (ARMFILE / REQLOG = name or -)
#   KIND prep: ID prep SUITE                                       -> g4d_prep.sh SUITE GPU
# After a job: g4d/done/ID (with its rc). Stops when the queue is empty or g4d/STOP exists.
cd /home/project-b/LJW/agentbench2/g12/ana
G=$1; PORT=$2
Q=g4d/queue.txt
LG=logs/g4d_lanes.log
mkdir -p g4d/done
# G4D: put a job that a container restart interrupted back at the front of the queue (it has no done marker)
if [ -s g4d/current_$PORT.txt ]; then
  CUR=$(cat g4d/current_$PORT.txt); ID0=$(echo "$CUR" | awk '{print $1}')
  if [ ! -f g4d/done/$ID0 ]; then
    flock g4d/queue.lock python3 -c "import sys; q='g4d/queue.txt'; s=open(q).read(); open(q,'w').write('-|' + sys.argv[1] + chr(10) + s)" "$CUR"
    echo "$(date '+%F %T') lane $G: requeued the interrupted job $ID0" >> $LG
  fi
  rm -f g4d/current_$PORT.txt
fi
while true; do
  [ -f g4d/STOP ] && break
  JOB=$(flock g4d/queue.lock python3 - "$Q" <<'PY'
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
  echo "$JOB" > g4d/current_$PORT.txt
  eval "set -- $JOB"
  ID=$1; KIND=$2
  if [ "$KIND" = ep ]; then
    AB_ARMFILE=$3 AB_REQLOG=$8 bash run_g4d_slice.sh $4 $PORT $G $5 $6 "$7"
    RC=$?
  elif [ "$KIND" = prep ]; then
    bash g4d_prep.sh $3 $G
    RC=$?
  elif [ "$KIND" = am ]; then
    shift 2
    bash g12am_job.sh $G "$@"
    RC=$?
  else
    RC=99
  fi
  echo "rc=$RC $(date '+%F %T')" > g4d/done/$ID
  rm -f g4d/current_$PORT.txt
  echo "$(date '+%F %T') lane $G:$PORT done rc=$RC: $JOB" >> $LG
done
if [ ! -f g4d/STOP ] && [ ! -s g4d/queue.txt ]; then /home/project-b/LJW/tau2-steer/.venv/bin/python g4d_report.py banking slack travel > logs/g4d_report.out 2>&1; echo "$(date '+%F %T') G4D_REPORT rc=$?" >> $LG; fi
echo "$(date '+%F %T') lane $G:$PORT exit" >> $LG
