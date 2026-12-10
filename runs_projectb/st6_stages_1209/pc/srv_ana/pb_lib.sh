#!/bin/bash
# Shared by pb_chain.sh and pb_arms.sh (PLAN.md "PB"). Needs G (GPU index), LANE, PORT, LG set by the caller.
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
cd /home/project-b/LJW/agentbench2/ana || exit 1
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True AB_FORBIDDEN_GPUS=1,3,4,5
mkdir -p pb/logs pb/runs pb/locks
STOPF=${STOPF:-pb/STOP}
say() { echo "$(date '+%F %T') $LANE gpu $G: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP ($STOPF)"; exit 0; }; }
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }

# serve_run ARM ARMFILE EDITPOS SETFOLD TASKFOLD OUT CATS DONEKEY
serve_run() {
  local ARM=$1 AF=$2 EP=$3 SF=$4 TF=$5 OUT=$6 CT=$7 DK=${8:-$6}
  stop
  [ -e pb/runs/$DK.DONE ] && return 0
  guard
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=$AF PB_EDITPOS=$EP PB_SETFOLD=$SF PB_TAG=$OUT PB_MEM=${PB_MEM:-0.85} \
    $VPY -u ${PB_SERVER:-pb_serve.py} >> pb/logs/serve_$OUT.log 2>&1 &
  local SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $SP 2> /dev/null || { say "server died before ready: $OUT"; exit 4; }
    sleep 5
  done
  say "server up $OUT pid $SP"
  local FO="" CO=""
  [ "$TF" != all ] && FO="--fold $TF"
  [ -n "$CT" ] && [ "$CT" != all ] && CO="--cats $CT"
  $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane $LANE $FO $CO --subset ${PB_SUBSET:-all} \
    --workers ${PB_WORKERS:-48} >> pb/logs/run_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_$OUT.log; echo >> pb/logs/serve_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "run $OUT rc=$rc"
  [ $rc = 0 ] || exit 5
  touch pb/runs/$DK.DONE
}

# arms_of EXP [PHASE]: runs every arm of pb/arms_<EXP>.json on this lane: set fold 0 on fold-1 tasks, set fold 1 on fold-0 tasks.
# PHASE all (default) | screen (the 25 % screen scenarios, pb_common.is_screen) | rest (the other 75 %; same output files, appended)
arms_of() {
  local EXP=$1 PH=${2:-all}
  local AF=arms_$EXP.json
  local EP=$($HPY -c "import json;print(json.load(open('pb/$AF'))['edit'])")
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  for A in $($HPY -c "import json;print(' '.join(json.load(open('pb/$AF'))['arms']))"); do
    PB_SUBSET=$PH serve_run $A $AF $EP 0 1 ${EXP}_${A}_s0_$LANE "$CT" ${EXP}_${A}_s0_${LANE}_$PH
    PB_SUBSET=$PH serve_run $A $AF $EP 1 0 ${EXP}_${A}_s1_$LANE "$CT" ${EXP}_${A}_s1_${LANE}_$PH
  done
  touch pb/ARMS_${EXP}_${PH}_$LANE
  if [ -e pb/ARMS_${EXP}_${PH}_a6000 ] && [ -e pb/ARMS_${EXP}_${PH}_a5000 ]; then $HPY ab_pb.py report $EXP > /dev/null 2>> $LG; fi
}

# screen_then_confirm EXP: screen phase on both lanes, decision once (ab_pb.py screen), then the rest only if the screen passes
screen_then_confirm() {
  local EXP=$1
  arms_of $EXP screen
  until [ -e pb/ARMS_${EXP}_screen_a6000 ] && [ -e pb/ARMS_${EXP}_screen_a5000 ]; do stop; sleep 60; done
  if mkdir pb/locks/screen_$EXP 2> /dev/null; then
    if $HPY ab_pb.py screen $EXP >> $LG 2>&1; then touch pb/SCREEN_${EXP}_PASS; else touch pb/SCREEN_${EXP}_FAIL; fi
  fi
  until [ -e pb/SCREEN_${EXP}_PASS ] || [ -e pb/SCREEN_${EXP}_FAIL ]; do stop; sleep 30; done
  [ -e pb/SCREEN_${EXP}_FAIL ] && { say "screen $EXP failed: no confirmation run"; return 0; }
  arms_of $EXP rest
}

# replay_run SERVER_ARM ROW_ARM ARMFILE EDITPOS SETFOLD EXP CATS: one decision-step replay run (pb_replay.py) of this lane's fold-(1-SETFOLD)
# units of units_<EXP>.json against a server with SERVER_ARM (base = no edit) -> pb/replay/<EXP>_<ROW_ARM>_s<SETFOLD>_<LANE>.jsonl
replay_run() {
  local SA=$1 RA=$2 AF=$3 EP=$4 SF=$5 EXP=$6 CT=$7
  local OUT=${EXP}_${RA}_s${SF}_$LANE
  stop
  [ -e pb/replay/$OUT.DONE ] && return 0
  guard
  mkdir -p pb/replay
  local SP="" k i NEED
  NEED=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $G | awk -v m=${PB_MEM:-0.85} '{printf "%d", $1 * m + 512}')
  for k in 1 2 3 4 5 6; do
    for i in $(seq 1 120); do
      [ "$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ')" -ge $NEED ] && break
      stop
      sleep 30
    done
    CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$SA PB_ARMFILE=$AF PB_EDITPOS=$EP PB_SETFOLD=$SF PB_TAG=replay_$OUT PB_MEM=${PB_MEM:-0.85} \
      $VPY -u ${PB_SERVER:-pb_serve.py} >> pb/logs/serve_replay_$OUT.log 2>&1 &
    SP=$!
    for i in $(seq 1 240); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
      kill -0 $SP 2> /dev/null || { SP=""; break; }
      sleep 5
    done
    [ -n "$SP" ] && break
    say "server died before ready: replay $OUT (attempt $k of 6; waiting for $NEED MiB free on GPU $G)"
    sleep 60
  done
  [ -n "$SP" ] || { say "server died before ready: replay $OUT"; exit 4; }
  say "server up replay $OUT pid $SP"
  local CO=""
  [ -n "$CT" ] && [ "$CT" != all ] && CO="--cats $CT"
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $RA --setfold $SF --lane $LANE --out $OUT $CO \
    --workers ${PB_WORKERS:-32} >> pb/logs/replay_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc"
  [ $rc = 0 ] || exit 5
  touch pb/replay/$OUT.DONE
}

# replay_of EXP: base_r, H1024, rH1024 of pb/arms_<EXP>.json, both set folds, this lane; rreport EXP when both lanes finish
replay_of() {
  local EXP=$1
  local AF=arms_$EXP.json
  local EP=$($HPY -c "import json;print(json.load(open('pb/$AF'))['edit'])")
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  for SF in 0 1; do
    replay_run base base_r $AF $EP $SF $EXP "$CT"
    replay_run H1024 H1024 $AF $EP $SF $EXP "$CT"
    replay_run rH1024 rH1024 $AF $EP $SF $EXP "$CT"
  done
  touch pb/REPLAY_${EXP}_$LANE
  if [ -e pb/REPLAY_${EXP}_a6000 ] && [ -e pb/REPLAY_${EXP}_a5000 ]; then $HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG; fi
}
