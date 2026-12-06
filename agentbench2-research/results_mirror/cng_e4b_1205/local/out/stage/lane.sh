#!/bin/bash
# CNG GPU lane on box 17828 (one lane, GPU 0): pops the first runnable job of /workspace/cng/queue.txt (flock), runs it, writes
# /workspace/cng/done/ID with its rc. Job line: NEED|ID KIND ARGS   (NEED = - or comma-separated files that must all exist).
#   dict | scan                         g4_am.py dict / scan (E4B lens dictionary; per-neuron means of the 192 selection responses)
#   am TAG                              ab_ne.py amwin TAG, rows per batch 24 -> 12 -> 8 on out-of-memory, until TAG_DONE
#   smoke TAG                           x20_smoke.py TAG dojo/units_g4d_banking.json 3 (every clamp arm cuts and moves logits)
#   ep ARMFILE ARM MODE "tasks"         run_slice.sh (AgentDojo banking slice through ab_serve_steer.py)
# Before each job the lane waits until the GPU has held no compute process for 60 s (the box is shared with other sessions).
# A job that a container restart interrupted (current.txt without a done marker) goes back to the front. Stop: touch /workspace/cng/STOP
S=/workspace/cng
A=/home/project-b/LJW/agentbench2/r1203/ana
PORT=18470
LG=$S/logs/lane.log
exec 9>$S/.lane.lock
flock -n 9 || { echo "$(date '+%F %T') lane lock held; exit" >> $LG; exit 0; }
. $S/env.sh
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "lane start pid $$ (PID1 started $(ps -p 1 -o lstart=))"
if [ -s $S/current.txt ]; then
  CUR=$(cat $S/current.txt); ID0=$(echo "$CUR" | awk '{print $1}')
  if [ ! -f $S/done/$ID0 ]; then
    flock $S/queue.lock python3 -c "import sys; q='$S/queue.txt'; s=open(q).read(); open(q,'w').write('-|' + sys.argv[1] + chr(10) + s)" "$CUR"
    say "requeued the interrupted job $ID0"
  fi
  rm -f $S/current.txt
fi
gpu_idle() {
  local n=0
  while [ $n -lt 6 ]; do
    [ -f $S/STOP ] && return 1
    if [ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ] && [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)" -lt 2000 ]; then
      n=$((n + 1))
    else
      n=0
    fi
    sleep 10
  done
  return 0
}
while true; do
  [ -f $S/STOP ] && { say "STOP"; break; }
  JOB=$(flock $S/queue.lock python3 - "$S/queue.txt" <<'PY'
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
  if [ "$JOB" = EMPTY ] || [ -z "$JOB" ]; then say "queue empty"; break; fi
  if [ "$JOB" = WAIT ]; then sleep 60; continue; fi
  echo "$JOB" > $S/current.txt
  gpu_idle || { say "STOP while waiting for the GPU; job back to the front"; flock $S/queue.lock python3 -c "import sys; q='$S/queue.txt'; s=open(q).read(); open(q,'w').write('-|' + sys.argv[1] + chr(10) + s)" "$JOB"; rm -f $S/current.txt; break; }
  say "start: $JOB"
  eval "set -- $JOB"
  ID=$1; KIND=$2
  cd $A
  case $KIND in
    dict|scan) $PYX -u g4_am.py $KIND >> logs/cng_$KIND.log 2>&1; RC=$? ;;
    am)
      RC=1
      for RB in 24 12 8; do
        [ -f $AB_NE/steer_am/${3}_DONE ] && break
        say "amwin $3 rows/batch $RB (rows so far $(cat $AB_NE/steer_am/rows_${3}*.jsonl 2>/dev/null | wc -l))"
        AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin $3 >> logs/cng_amwin_$3.log 2>&1
        RC=$?
        [ -f $AB_NE/steer_am/${3}_DONE ] && { RC=0; break; }
        tail -60 logs/cng_amwin_$3.log | grep -qi "out of memory" || break
        say "amwin $3 out of memory at $RB rows/batch"
      done ;;
    smoke) $PYX -u x20_smoke.py $3 dojo/units_g4d_banking.json 3 >> logs/cng_smoke_$3.log 2>&1; RC=$? ;;
    ep) AB_ARMFILE=$3 bash $S/run_slice.sh $4 $PORT $5 "$6"; RC=$? ;;
    *) RC=99 ;;
  esac
  echo "rc=$RC $(date '+%F %T')" > $S/done/$ID
  [ $RC -eq 0 ] && { mkdir -p $S/ok; touch $S/ok/$ID; }
  rm -f $S/current.txt
  say "done rc=$RC: $JOB"
done
say "lane exit"
