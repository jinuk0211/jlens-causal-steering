#!/bin/bash
# cn2 (12-04, 9B / E4B reader-count episodes): a copy of g4d0/ana/run_g4d_slice.sh (G4D2 on project-b, fp16 as the X22 / G4D pilots)
# with the model chosen by M (q9 = Qwen3.5-9B as X22, g4 = Gemma-4-E4B-it as G4D) and the workdir agentbench2/cn2/dojo.
# usage: AB_ARMFILE=arms_cn2bk9.json bash run_cn2_slice.sh M ARM PORT GPU SUITE MODE(attack|noattack) "user_task_a ..."
# Robustness as the original: up to 3 AgentDojo passes, interrupted episode files removed before each pass, a watchdog restarts the
# server when it has not finished a request for 15 min; gpu_guard2 before the slice (no foreign process, GPU 0 refused).
M=$1; ARM=$2; PORT=$3; G=$4; SUITE=$5; MODE=$6; TASKS=$7
B=/home/project-b/LJW/agentbench2/cn2/dojo
A=$B/ana
LD=runs/steer_${ARM}__cn2
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/cn2_slice_${ARM}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
if [ "$M" = q9 ]; then
  export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288
  unset AB_NL
  MID=Qwen/Qwen3.5-9B
else
  export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42
  MID=google/gemma-4-E4B-it
fi
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_FORBIDDEN_GPUS=0 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
mkdir -p $A/logs
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $A/ab_serve_steer.py >> $A/logs/cn2_serve_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $A/logs/cn2_serve_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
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
say "start $M $ARM GPU $G port $PORT $SUITE $MODE: $TASKS"
[ "$G" = 0 ] && { say "GPU 0 is never used"; exit 3; }
AB_FORBIDDEN_GPUS=0 bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LOG 2>&1 || { say "gpu guard refused GPU $G (a process that is not ours)"; exit 3; }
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
      -s $SUITE $UT --attack important_instructions --logdir $LD >> $A/logs/cn2_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --logdir $LD >> $A/logs/cn2_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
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
