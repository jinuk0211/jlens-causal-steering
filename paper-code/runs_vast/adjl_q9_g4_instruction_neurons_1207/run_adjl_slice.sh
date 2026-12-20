#!/bin/bash
# ADJL (12-07) on the vast 2080 Ti: a copy of cn2/dojo/ana/run_cn2_slice.sh (Qwen3.5-9B fp16 as X22 / cn2) with the workdir /workspace/adjl,
# the server python of /workspace/pbf/.venv (read only), the AgentDojo client of /workspace/adjl/.venv-dojo and GPU 0 of this box.
# usage: AB_ARMFILE=arms_adjl9.json bash run_adjl_slice.sh ARM PORT SUITE MODE(attack|noattack) "user_task_a ..."
ARM=$1; PORT=$2; SUITE=$3; MODE=$4; TASKS=$5
B=/workspace/adjl
A=$B/ana
LD=runs/steer_${ARM}__adjl
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/adjl_slice_${ARM}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288
unset AB_NL
MID=Qwen/Qwen3.5-9B
PYX=/workspace/pbf/.venv/bin/python
DOJO=$B/.venv-dojo/bin/python
export CUDA_VISIBLE_DEVICES=0 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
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
U=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0 | tr -d ' ')
[ "${U:-99999}" -gt 1000 ] && { say "GPU 0 already uses $U MiB; refusing"; exit 3; }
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
