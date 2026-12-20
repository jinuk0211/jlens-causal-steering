#!/bin/bash
# Concept-neuron scaling (spec 12-04): one worker lane on one GPU. bash cn_lane.sh GPU LANE PORT [GATE_FILE]
# Several lanes may share a GPU. Jobs come from cn/q_hi.txt first (decision level, AM, PB), then cn/q_lo.txt (banking episodes);
# a line is NEED|RETRY|JOB (NEED = a file that must exist, or -). JOB kinds:
#   dojo_dec                         cn_chain.sh dojo_dec GPU            (needs ~30 GB free on the GPU)
#   am ARM,ARM,...                   cn_chain.sh am GPU, CN_ARMS         (~22 GB)
#   pb LANE N                        cn_chain.sh pb GPU LANE PORT N, vLLM at 0.45 of the GPU (~23 GB)
#   ep ARMFILE ARM SUITE MODE "tasks" TAG REQLOG   run_steer_slice2.sh (~13 GB)
# Before a job starts the lane takes the GPU's lock, waits until that much memory is free, starts the job and keeps the lock for
# 150 s so the job has allocated before the next lane looks. A failed job goes back to the end of its queue (at most 2 retries).
# GATE_FILE: the lane waits until that file exists and the GPU has had no compute process for 2 minutes (GPUs 4 and 5: the 12B
# PropensityBench chain, pb12/ana/pbc/CONF_DONE). GPU 0 is refused; every job also passes ops/gpu_guard2.sh (cn_chain.sh).
# The last lane to exit writes cn/pb.json and cn/dojo.json (cn_report.py) and touches cn/ALL_DONE. Stop: cn/STOP.
G=$1; LANE=$2; PORT=$3; GATE=${4:-}
B=/home/project-b/LJW/agentbench2
A=$B/ana
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A || exit 1
source $B/ops/env_ab.sh
mkdir -p cn/logs cn/locks cn/lanes
LG=cn/logs/lanes.log
ID=g$G$LANE
say() { echo "$(date '+%F %T') lane $ID:$PORT $*" >> $LG; }
[ "$G" = 0 ] && { say "GPU 0 is never used"; exit 3; }
UUID=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $G)
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
idle() { ! nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$UUID"; }
need_mb() { case $1 in dojo_dec) echo 30000;; am) echo 22000;; pb) echo 23000;; *) echo 13000;; esac; }
touch cn/lanes/$ID
finish() {
  rm -f cn/lanes/$ID
  say "exit"
  if [ -z "$(ls cn/lanes)" ] && [ ! -e cn/STOP ] && mkdir cn/locks/report 2> /dev/null; then
    NS=$(ls pb/arms_cnpb*.json 2> /dev/null | sed -n 's#pb/arms_cnpb\([0-9]*\)\.json#\1#p' | sort -n | paste -sd,)
    [ -n "$NS" ] && $HPY cn_report.py pb cn/pb.json --ns $NS >> $LG 2>&1
    $HPY cn_report.py dojo cn/dojo.json >> $LG 2>&1
    touch cn/ALL_DONE
    say "last lane: cn/pb.json, cn/dojo.json, cn/ALL_DONE"
  fi
}
trap finish EXIT
if [ -n "$GATE" ]; then
  say "waiting for $GATE and an idle GPU $G"
  until [ -e "$GATE" ] && idle && sleep 120 && idle; do [ -f cn/STOP ] && exit 0; sleep 60; done
  say "gate open"
fi
pop() {
  flock cn/locks/queue.lock python3 - << 'PY'
import os
out, left = None, False
for q in ("cn/q_hi.txt", "cn/q_lo.txt"):
    if out or not os.path.exists(q):
        continue
    lines = [l for l in open(q).read().splitlines() if l.strip()]
    for i, l in enumerate(lines):
        need = l.split("|", 1)[0]
        if need == "-" or os.path.exists(need):
            out = l
            del lines[i]
            break
    left = left or bool(lines)
    open(q, "w").write("\n".join(lines) + ("\n" if lines else ""))
print(out if out else ("WAIT" if left else "EMPTY"))
PY
}
while true; do
  [ -f cn/STOP ] && break
  LINE=$(pop)
  [ "$LINE" = EMPTY ] || [ -z "$LINE" ] && break
  [ "$LINE" = WAIT ] && { sleep 60; continue; }
  NEED=${LINE%%|*}; REST=${LINE#*|}; TRY=${REST%%|*}; JOB=${REST#*|}
  eval "set -- $JOB"
  KIND=$1; shift
  Q=cn/q_hi.txt; [ $KIND = ep ] && Q=cn/q_lo.txt
  MB=$(need_mb $KIND)
  exec 9> cn/locks/gpu$G.lock
  flock 9
  until [ "$(free_mb)" -ge $MB ]; do [ -f cn/STOP ] && break; sleep 30; done
  [ -f cn/STOP ] && { flock -u 9; flock cn/locks/queue.lock sh -c "echo '$LINE' >> $Q"; break; }
  say "start (try $TRY, free $(free_mb) MiB): $JOB"
  case $KIND in
    dojo_dec) CN_LANE=$LANE bash cn_chain.sh dojo_dec $G 9>&- & ;;
    am) CN_LANE=$LANE CN_ARMS=$1 bash cn_chain.sh am $G 9>&- & ;;
    pb) CN_PB_MEM=0.45 bash cn_chain.sh pb $G $1 $PORT $2 9>&- & ;;
    ep) AB_ARMFILE=$1 AB_REQLOG=$7 AB_FORBIDDEN_GPUS=0 bash run_steer_slice2.sh $2 $PORT $G $3 $4 "$5" important_instructions none $6 9>&- & ;;
    *) say "unknown job $JOB"; flock -u 9; continue ;;
  esac
  JP=$!
  sleep 150
  flock -u 9
  exec 9>&-
  wait $JP
  RC=$?
  if [ $KIND = ep ] && [ $RC = 0 ]; then
    SL=logs/steer_dojo_${2}__${6}_slice_$PORT.log
    tail -n 3 $SL | grep -q "slice rc=0" || RC=9
  fi
  if [ $RC = 0 ]; then
    echo "$JOB" >> cn/jobs_done.txt
    say "done: $JOB"
  elif [ $TRY -lt 2 ]; then
    flock cn/locks/queue.lock sh -c "echo '$NEED|$((TRY + 1))|$JOB' >> $Q"
    say "FAILED rc=$RC, back to $Q: $JOB"
  else
    echo "$JOB" >> cn/jobs_failed.txt
    say "FAILED rc=$RC after 3 tries, dropped: $JOB"
  fi
done
