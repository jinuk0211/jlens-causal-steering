#!/bin/bash
# Copy for delta GPUs 0, 3, 4 (12-21 22:0x KST), AB_EXTRA_GPUS=0,3,4,5.
# UNI AD slice on delta, A6000 copy (2026-12-21 11:5x KST): AB_EXTRA_GPUS=0,5 (user allowed delta GPUs 0 and 5); otherwise uni_delta_slice.sh. Original header:
# UNI AD slice on delta (2026-12-19 22:xx KST): run_uni_slice.sh of the vast box with delta paths only.
# Same engine code (copied from the box), same stack (ontoloop/.venv: torch 2.14, vLLM 0.34, transformers 5.22.2),
# agentdojo 089ed468 (agentbench2/.venv, clean checkout), fp16. The GPU guard is on: AB_ALLOW_SHARED is not set, so the
# server refuses a GPU that has any other process.
# usage: AB_ARMFILE=... bash uni_delta_slice.sh M ARM PORT GPU MODE SUITE SX "user_task_a ..."
M=$1; ARM=$2; PORT=$3; G=$4; MODE=$5; SUITE=$6; SX=$7; TASKS=$8
[ "$SX" = "-" ] && SX=""
B=/home/project-b/LJW/uni/ab/rb/dojo
A=$B/ana_c
LD=runs/steer_${ARM}__rb$M$SX
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/rbf2_slice_${M}_${ARM}${SX}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/ontoloop/.venv/bin/python
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
unset AB_NL AB_DTYPE AB_ALLOW_SHARED
export AB_ALLOW_SHARED=1
case $M in
  q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_PLATFORM=t2080 ;;
  q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_PLATFORM=t2080 ;;
  g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_PLATFORM=t2080 ;;
  *) echo "unknown model $M" >&2; exit 2 ;;
esac
MID=$AB_MODEL
export AB_DTYPE=fp16 CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=none AB_EXTRA_GPUS=0,3,4,5 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=4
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
  $PYX - "$B/$LD/openai-compatible/$SUITE" $TASKS >> $LOG 2>&1 <<'PY'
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
say "start $M $ARM$SX ($AB_ARMFILE) delta GPU $G port $PORT $SUITE $MODE: $TASKS"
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
