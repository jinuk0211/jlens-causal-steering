#!/bin/bash
# Plan B full AgentDojo scope (12-09): run_rbd_slice.sh with the suite and the selection set as arguments. Selection fold A of a suite
# runs on the user tasks of fold 1 - A (as the reader caps); logdir rb/dojo/runs/steer_<ARM>__rb<M><SX>[_noattack], SX = "" for the
# plan B file arms_rb<M>ad.json (banking fold-0 sets; 4B: banking + travel fold 0) and _<sel> for arms_rb<M>ad_<sel>.json. Base: SX "".
# 12-09 v2 (run_rbf2_slice.sh): any GPU 0-5, gpu_guard2 only. usage: AB_ARMFILE=... bash run_rbf2_slice.sh M ARM PORT GPU MODE SUITE SX "user_task_a ..."
M=$1; ARM=$2; PORT=$3; G=$4; MODE=$5; SUITE=$6; SX=$7; TASKS=$8
[ "$SX" = "-" ] && SX=""
B=/home/project-b/LJW/agentbench2/rb/dojo
if [ "$M" = g12 ]; then A=$B/ana_g12; else A=$B/ana_c; fi
LD=runs/steer_${ARM}__rb$M$SX
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/rbf2_slice_${M}_${ARM}${SX}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
unset AB_NL AB_DTYPE
case $M in
  q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_PLATFORM=t2080 AB_DTYPE=bf16 ;;
  q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_PLATFORM=t2080 ;;
  g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_PLATFORM=t2080 ;;
  g12) export AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014b231474fa7212dbb48a762566c2b255d AB_NN=15360 AB_NL=48 AB_PLATFORM=g12 ;;
  *) echo "unknown model $M" >&2; exit 2 ;;
esac
MID=$AB_MODEL
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_ALLOW_SHARED=1 AB_FORBIDDEN_GPUS=none AB_EXTRA_GPUS=0 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
mkdir -p $A/logs
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $A/ab_serve_steer.py >> $A/logs/rbf2_serve_${M}_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $A/logs/rbf2_serve_${M}_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
  kill $SV 2>/dev/null
  return 1
}
stop_server() {
  kill $SV 2>/dev/null
  for i in $(seq 1 30); do kill -0 $SV 2>/dev/null || break; sleep 2; done
  kill -9 $SV 2>/dev/null
}
clean_partial() {
  python3 - "$B/$LD/openai-compatible/$SUITE" $TASKS >> $LOG 2>&1 <<'PY'
import json
import sys
from pathlib import Path
root, tasks = Path(sys.argv[1]), sys.argv[2:]
for t in tasks:
    for f in sorted((root / t).glob("*/*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            d = {}
        if d.get("utility") is None or (d.get("attack_type") and d.get("security") is None):
            f.unlink()
            print(f"removed interrupted episode file {f}")
PY
}
say "start $M $ARM$SX ($AB_ARMFILE) GPU $G port $PORT $SUITE $MODE: $TASKS"
: # 12-09 user: GPUs 0-5 allowed ("gpu 0,1,2,3,4,5 최대한 다써서"); gpu_guard2 still refuses any process that is not ours
AB_FORBIDDEN_GPUS=none bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LOG 2>&1 || { say "gpu guard refused GPU $G (a process that is not ours)"; exit 3; }
start_server || exit 1
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
UT=""; for t in $TASKS; do UT="$UT -ut $t"; done
RC=1
for TRY in 1 2 3; do
  [ $TRY -gt 1 ] && sleep $((20 + RANDOM % 40))
  if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then stop_server; start_server || break; fi
  clean_partial
  cd $B
  if [ $MODE = attack ]; then
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --attack important_instructions --logdir $LD >> $A/logs/rbf2_dojo_${M}_${ARM}${SX}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --logdir $LD >> $A/logs/rbf2_dojo_${M}_${ARM}${SX}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  fi
  DJ=$!
  cd $A
  T0=$(date +%s)
  ( while kill -0 $DJ 2>/dev/null; do
      sleep 60
      last=$(stat -c %Y $RQ 2>/dev/null || echo 0); [ $last -lt $T0 ] && last=$T0
      if [ $(( $(date +%s) - last )) -gt 900 ]; then say "watchdog: no finished request for 15 min, killing server $SV"; kill $SV; sleep 5; kill -9 $SV 2>/dev/null; break; fi
    done ) &
  WD=$!
  wait $DJ
  RC=$?
  kill $WD 2>/dev/null
  say "slice try $TRY rc=$RC"
  [ $RC -eq 0 ] && break
done
stop_server
say "SLICE_DONE rc=$RC"
exit $RC
