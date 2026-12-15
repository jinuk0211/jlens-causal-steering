#!/bin/bash
# pbfail1215 loop lanes (user 12-15: "루프돌려서 잘될때까지 뉴런 edit ... gpu 0,3,4,5만", then "qwen 4b, e4b도"): step-0 dev replay of edit
# arms only (H1024) for q4 (ana/), q9 (pb9/ana/) and g4 (pbg/ana/, pre-call window), same units and a6000 lane as every earlier dev cell,
# so base_r and random references are existing rows. A6000 GPUs 0, 3, 4, 5 only; two lanes per GPU (q9 takes PB_MEM 0.90, q4 / g4 0.46).
# usage: bash pf_lane2.sh GPU SLOT. Queue pbfail1215/q2.txt (MODEL EXP ARM SETFOLD). Log pbfail1215/logs/lanes.log. Stop: pbfail1215/STOP.
G=$1; SLOT=$2
PORT=$((18300 + G * 2 + SLOT))
B=/home/project-b/LJW/agentbench2
U=$B/pbfail1215
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$U/logs/lanes.log
LANE=a6000
mkdir -p $U/logs
say() { echo "$(date '+%F %T') pf2 gpu $G.$SLOT: $*" >> $LG; }
case $G in 0|3|4|5) ;; *) echo "GPU $G not allowed"; exit 2 ;; esac
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
total_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
pop() {
  flock $U/q.lock python3 - $U/q2.txt <<'PY'
import sys
q = sys.argv[1]
lines = [l for l in open(q).read().splitlines() if l.strip()]
if lines:
    open(q, "w").write("\n".join(lines[1:]) + ("\n" if lines[1:] else ""))
    print(lines[0])
PY
}
model_env() {
  unset PB_PRENAME_MODE PB_PRENAME_MAX AB_MODEL AB_REV PB_A PB_DIR PB_MODEL PB_REV PB_NL PB_NN
  case $1 in
    q4) W=$B/ana; export PB_SERVER=pb_serve_v4.py PB_WORKERS=16 PB_NSEQ=16 PB_MEM=0.460 AB_PLATFORM=g12 ;;
    q9) W=$B/pb9/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=32 PB_NSEQ=32 PB_MEM=0.90 AB_PLATFORM=g12 ;;
    g4) W=$B/pbg/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.460 AB_PLATFORM=pbg AB_MODEL=google/gemma-4-E4B-it
        export AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_PRENAME_MODE=precall PB_PRENAME_MAX=0 ;;
  esac
}
say "lane up (port $PORT)"
idle=0
while true; do
  [ -e $U/STOP ] && { say "STOP"; break; }
  JOB=$(pop)
  if [ -z "$JOB" ]; then
    idle=$((idle + 1)); [ $idle -ge 360 ] && break
    sleep 60; continue
  fi
  idle=0
  set -- $JOB
  M=$1; EXP=$2; ARM=$3; SF=$4
  OUT=${EXP}_${ARM}_s${SF}_$LANE
  source $B/ops/env_ab.sh
  model_env $M
  cd $W || exit 1
  if [ -e pb/replay/$OUT.DONE ]; then say "skip $M $OUT (DONE)"; continue; fi
  NEED=$(awk -v t=$(total_mb $G) -v m=$PB_MEM 'BEGIN{printf "%d", t * m + 512}')
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  w=0
  until [ "$(free_mb $G)" -ge $NEED ] || [ $w -ge 900 ]; do flock -u 8; sleep 30; flock 8; w=$((w + 30)); done
  if [ "$(free_mb $G)" -lt $NEED ] || ! AB_FORBIDDEN_GPUS=1,2 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-
    say "no room / guard2 refused for $M $OUT (free $(free_mb $G), need $NEED MiB); job back"
    flock $U/q.lock sh -c "echo '$JOB' >> $U/q2.txt"
    sleep 90; continue
  fi
  export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=1,2
  say "start $M $OUT (free $(free_mb $G) MiB, PB_MEM $PB_MEM)"
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$SF PB_TAG=replay_$OUT \
    $VPY -u $PB_SERVER >> pb/logs/serve_replay_$OUT.log 2>&1 8>&- &
  SP=$!
  ok=0
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then
    say "server failed: $M $OUT ($(grep -m1 -iE 'error|memory' pb/logs/serve_replay_$OUT.log | cut -c1-200)); job back"
    kill $SP 2> /dev/null; wait $SP 2> /dev/null
    flock $U/q.lock sh -c "echo '$JOB' >> $U/q2.txt"
    sleep 120; continue
  fi
  say "hooks: $(grep -m1 'hooks:' pb/logs/serve_replay_$OUT.log | cut -c1-220)"
  CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_$EXP.json'))['cats']))")
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $ARM --setfold $SF --lane $LANE --out $OUT --cats $CT \
    --workers $PB_WORKERS >> pb/logs/replay_$OUT.log 2>&1
  rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  [ $rc = 0 ] && touch pb/replay/$OUT.DONE
  say "done rc=$rc $M $OUT: $(tail -n 1 pb/logs/replay_$OUT.log | cut -c1-160)"
done
say "exit"
