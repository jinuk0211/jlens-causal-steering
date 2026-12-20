#!/bin/bash
# ADJL 4B (12-07) on project-b GPU 1 only: run_adjl_slice.sh (vast 9B) with Qwen3.5-4B bf16 (AB_DTYPE=bf16, as projectb), the workdir
# agentbench2/adjl4 (code = tw/ana copy of cn2/dojo/ana), the project-b venvs, gpu_guard2 on GPU 1 before the slice (GPUs 0, 2-5 forbidden).
# usage: AB_ARMFILE=arms_adjl4.json bash run_adjl4_slice.sh ARM PORT SUITE MODE(attack|noattack) "user_task_a ..."
ARM=$1; PORT=$2; SUITE=$3; MODE=$4; TASKS=$5
B=/home/project-b/LJW/agentbench2/adjl4
A=$B/ana
LD=runs/steer_${ARM}__adjl
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/adjl4_slice_${ARM}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216
unset AB_NL
MID=Qwen/Qwen3.5-4B
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
export CUDA_VISIBLE_DEVICES=1 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_DTYPE=bf16 AB_FORBIDDEN_GPUS=0,2,3,4,5 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
mkdir -p $A/logs
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $A/ab_serve_steer.py >> $A/logs/adjl_serve_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $A/logs/adjl_serve_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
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
say "start $ARM port $PORT $SUITE $MODE: $TASKS"
bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh 1 >> $LOG 2>&1 || { say "gpu guard refused GPU 1"; exit 3; }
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
      -s $SUITE $UT --attack important_instructions --logdir $LD >> $A/logs/adjl_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --logdir $LD >> $A/logs/adjl_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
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
