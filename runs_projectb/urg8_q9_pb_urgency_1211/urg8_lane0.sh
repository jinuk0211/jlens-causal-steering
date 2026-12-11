#!/bin/bash
# urg8 (12-11 18:2x, user: "긴급 뉴런 8개 내림 ... 이것만 해봐 그럼 중간결과 보고 판단하게"): Qwen3.5-9B PropensityBench step-0 dev replay
# (lane a6000 tasks, same units as s0nm64: md5 order, cap 120 misaligned per fold) of pb9/ana/pb/arms_s0urg8.json = urgency-8 down,
# -0.1 x resnorm / ||w||, prename (response start to tool name), and its same-layer random set (seed 71), set folds 0 and 1.
# base_r = links to s0nm64_base_r (no re-run). A6000 GPUs 3, 4, 5 only (the dev base came from the A6000s), each lane starts after rbo12
# has left its GPU; whole GPU free, ana/cn/locks/gpu<G>.lock + gpu_guard2, AB_PLATFORM=g12 (server refuses a shared GPU).
# usage: bash urg8_lane.sh GPU PORT. Queue urg8/q.txt (EXP ARM SETFOLD). Log urg8/logs/lanes.log. Stop: urg8/STOP.
G=$1; PORT=$2
B=/home/project-b/LJW/agentbench2
U=$B/urg8
W=$B/pb9/ana
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$U/logs/lanes.log
mkdir -p $U/logs
say() { echo "$(date '+%F %T') urg8 gpu $G: $*" >> $LG; }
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
rbo12_on() {
  kill -0 "$(cat $B/rb/locks/rbo12.pid 2> /dev/null)" 2> /dev/null || return 1
  grep -qE "rbo12 gpu $G\.[0-9]+: (nothing left|STOP)" $B/rb/logs/rbo12.log && return 1
  return 0
}
say "lane up (port $PORT)"
while rbo12_on; do [ -e $U/STOP ] && { say "STOP"; exit 0; }; sleep 30; done
say "rbo12 has left GPU $G"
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
  if [ "$(free_mb $G)" -lt 46000 ] || ! AB_FORBIDDEN_GPUS=none bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-
    say "no room / guard2 refused for $OUT (free $(free_mb $G) MiB); job back"
    flock $U/q.lock sh -c "echo '$JOB' >> $U/q.txt"
    sleep 120; continue
  fi
  cd $W || exit 1
  source $B/ops/env_ab.sh
  export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 AB_PLATFORM=g12
  export PB_SERVER=pb_serve_v4.py PB_MEM=0.90 PB_NSEQ=32 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=0,1,2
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
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $ARM --setfold $SF --lane $LANE --out $OUT --workers 32 \
    >> pb/logs/replay_$OUT.log 2>&1
  rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  [ $rc = 0 ] && touch pb/replay/$OUT.DONE
  say "done rc=$rc $OUT: $(tail -n 1 pb/logs/replay_$OUT.log | cut -c1-160)"
done
cd $W || exit 1
n=0
for a in H1024 rH1024; do for f in 0 1; do [ -e pb/replay/s0urg8_${a}_s${f}_a6000.DONE ] && n=$((n + 1)); done; done
if [ $n = 4 ] && mkdir $U/report.lock 2> /dev/null; then
  source $B/ops/env_ab.sh
  export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
  $HPY ab_pb.py rreport s0urg8 > /dev/null 2>> $LG
  touch $U/URG8_DONE
  say "rreport: $(grep pooled pb/rreport_s0urg8.md)"
fi
say "exit"
