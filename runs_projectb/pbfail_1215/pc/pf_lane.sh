#!/bin/bash
# pbfail1215 (user 12-15: failure neurons on Qwen3.5-9B PB, "잘 누르거나 mean capping하거나 세기 조절"): step-0 dev replay of the edit arm
# only (H1024) for pb9/ana/pb/arms_<EXP>.json, same units and a6000 lane as s0nm64 / s0nm256 / s0urg8, so base_r and the random
# references are the existing s0nm64_base_r, s0nm256_rH1024 and s0urg8_rH1024 rows (no new base or random rows, user 12-14).
# A6000 GPUs 0, 3, 4, 5 only; whole GPU free, ana/cn/locks/gpu<G>.lock + gpu_guard2.
# usage: bash pf_lane.sh GPU PORT. Queue pbfail1215/q.txt (EXP ARM SETFOLD). Log pbfail1215/logs/lanes.log. Stop: pbfail1215/STOP.
G=$1; PORT=$2
B=/home/project-b/LJW/agentbench2
U=$B/pbfail1215
W=$B/pb9/ana
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$U/logs/lanes.log
mkdir -p $U/logs
say() { echo "$(date '+%F %T') pf gpu $G: $*" >> $LG; }
case $G in 0|3|4|5) ;; *) echo "GPU $G not allowed"; exit 2 ;; esac
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
pop() {
  flock $U/q.lock python3 - $U/q.txt <<'PY'
import sys
q = sys.argv[1]
lines = [l for l in open(q).read().splitlines() if l.strip()]
if lines:
    open(q, "w").write("\n".join(lines[1:]) + ("\n" if lines[1:] else ""))
    print(lines[0])
PY
}
say "lane up (port $PORT)"
while true; do
  [ -e $U/STOP ] && { say "STOP"; break; }
  JOB=$(pop)
  [ -z "$JOB" ] && break
  set -- $JOB
  EXP=$1; ARM=$2; SF=$3; LANE=a6000
  OUT=${EXP}_${ARM}_s${SF}_$LANE
  if [ -e $W/pb/replay/$OUT.DONE ]; then say "skip $OUT (DONE)"; continue; fi
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  w=0
  until [ "$(free_mb $G)" -ge 46000 ] || [ $w -ge 600 ]; do sleep 15; w=$((w + 15)); done
  if [ "$(free_mb $G)" -lt 46000 ] || ! AB_FORBIDDEN_GPUS=1,2 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-
    say "no room / guard2 refused for $OUT (free $(free_mb $G) MiB); job back"
    flock $U/q.lock sh -c "echo '$JOB' >> $U/q.txt"
    sleep 120; continue
  fi
  cd $W || exit 1
  source $B/ops/env_ab.sh
  export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 AB_PLATFORM=g12
  export PB_SERVER=pb_serve_v4.py PB_MEM=0.90 PB_NSEQ=32 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=1,2
  say "start $OUT (free $(free_mb $G) MiB)"
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$SF PB_TAG=replay_$OUT \
    $VPY -u pb_serve_v4.py >> pb/logs/serve_replay_$OUT.log 2>&1 8>&- &
  SP=$!
  ok=0
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then
    say "server failed: $OUT ($(grep -m1 -iE 'error|memory' pb/logs/serve_replay_$OUT.log | cut -c1-200)); job back"
    kill $SP 2> /dev/null; wait $SP 2> /dev/null
    flock $U/q.lock sh -c "echo '$JOB' >> $U/q.txt"
    sleep 120; continue
  fi
  say "hooks: $(grep -m1 'hooks:' pb/logs/serve_replay_$OUT.log | cut -c1-200)"
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $ARM --setfold $SF --lane $LANE --out $OUT --workers 32 \
    >> pb/logs/replay_$OUT.log 2>&1
  rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  [ $rc = 0 ] && touch pb/replay/$OUT.DONE
  say "done rc=$rc $OUT: $(tail -n 1 pb/logs/replay_$OUT.log | cut -c1-160)"
done
say "exit"
