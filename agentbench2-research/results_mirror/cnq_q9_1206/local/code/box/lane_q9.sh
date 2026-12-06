#!/bin/bash
# CNQ GPU lane on box 17828 (one lane, GPU 0): the CNG lane (/workspace/cng/lane.sh) with the Qwen3.5-9B environment (env_q9.sh).
# Pops the first runnable job of /workspace/cnq/queue.txt (flock), runs it, writes /workspace/cnq/done/ID (rc) and ok/ID on rc 0.
# Job line: NEED|ID KIND ARGS   (NEED = - or comma-separated files that must all exist).
#   scan                        ab_ne.py amscan over the L9 selection responses (amgen_vllm.jsonl, america pair) with the layer
#                               residual norms (AB_SCAN_RESNORM) -> neq9/amscan.npy, amscan_meta.json, amscan_resnorm.npy
#   select                      cnq_select_am.py tags.jsonl SNAPSHOT (CPU): parity P1/P2, then neq9/steer_am/arms_cnq.json
#   am TAG                      ab_ne.py amwin TAG, rows per batch 16 -> 12 -> 8 on out-of-memory, until TAG_DONE
#   smoke TAG                   x20_smoke.py TAG dojo/units_x22_banking.json 3
#   ep ARMFILE ARM MODE "tasks" run_slice_q9.sh (AgentDojo banking slice through ab_serve_steer.py, port 18480)
# Before each job: the GPU has held no compute process for 60 s AND the CNG lane process is not running (CNG has priority).
# A job interrupted by a container restart goes back to the front. Stop: touch /workspace/cnq/STOP
S=/workspace/cnq
A=/home/project-b/LJW/agentbench2/r1203/ana
PORT=18480
LG=$S/logs/lane.log
exec 9>$S/.lane.lock
flock -n 9 || { echo "$(date '+%F %T') lane lock held; exit" >> $LG; exit 0; }
. $S/env_q9.sh
SNAP=$HF_HOME/hub/models--Qwen--Qwen3.5-9B/snapshots/$AB_REV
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
    if pgrep -f "/workspace/cng/lane.s[h]" > /dev/null; then n=0; sleep 30; continue; fi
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
    scan)
      AB_SCAN_NO_ORIG=1 AB_SCAN_CONDS=leaking_explicit-america_none,leaking_explicit-america_replacement \
      AB_EXTRA_UNITS=$AB_NE/steer_am/units_q9_pick.json AB_SCAN_RESNORM=1 $PYX -u ab_ne.py amscan >> logs/cnq_scan.log 2>&1
      RC=$?; [ $RC -eq 0 ] && [ ! -f $AB_NE/AMSCAN_DONE ] && RC=1 ;;
    select) $PYX -u $S/cnq_select_am.py $S/tags.jsonl $SNAP >> logs/cnq_select.log 2>&1; RC=$? ;;
    am)
      RC=1
      for RB in 16 12 8; do
        [ -f $AB_NE/steer_am/${3}_DONE ] && break
        say "amwin $3 rows/batch $RB (rows so far $(cat $AB_NE/steer_am/rows_${3}*.jsonl 2>/dev/null | wc -l))"
        AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin $3 >> logs/cnq_amwin_$3.log 2>&1
        RC=$?
        [ -f $AB_NE/steer_am/${3}_DONE ] && { RC=0; break; }
        tail -60 logs/cnq_amwin_$3.log | grep -qi "out of memory" || break
        say "amwin $3 out of memory at $RB rows/batch"
      done ;;
    smoke) $PYX -u x20_smoke.py $3 dojo/units_x22_banking.json 3 >> logs/cnq_smoke_$3.log 2>&1; RC=$? ;;
    ep) AB_ARMFILE=$3 bash $S/run_slice_q9.sh $4 $PORT $5 "$6"; RC=$? ;;
    *) RC=99 ;;
  esac
  echo "rc=$RC $(date '+%F %T')" > $S/done/$ID
  [ $RC -eq 0 ] && { mkdir -p $S/ok; touch $S/ok/$ID; }
  rm -f $S/current.txt
  say "done rc=$RC: $JOB"
done
say "lane exit"
