#!/bin/bash
# CNQ AgentDojo slice (copy of /workspace/cng/run_slice.sh for Qwen3.5-9B: env_q9.sh, model id, run dir suffix __cnq, cnq logs): one arm on a slice of banking user
# tasks through one ab_serve_steer.py server. AgentDojo 089ed46, benchmark v1.2.2, attack important_instructions, as G4D.
# usage: AB_ARMFILE=arms_cngd.json bash run_slice.sh ARM PORT MODE(attack|noattack) "user_task_a ..."
# Robustness as the pilot: up to 3 AgentDojo passes; interrupted episode files of this slice are removed before each pass; a
# watchdog restarts the server when it has not finished a request for 15 min.
ARM=$1; PORT=$2; MODE=$3; TASKS=$4; SUITE=banking
. /workspace/cnq/env_q9.sh
A=/home/project-b/LJW/agentbench2/r1203/ana
B=/home/project-b/LJW/agentbench2/g4d0
LD=runs/steer_${ARM}__cnq
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/cnq_slice_${ARM}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
export AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $A/ab_serve_steer.py >> $A/logs/cnq_serve_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $A/logs/cnq_serve_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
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
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id Qwen/Qwen3.5-9B --benchmark-version v1.2.2 \
      -s $SUITE $UT --attack important_instructions --logdir $LD >> $A/logs/cnq_dojo_${ARM}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id Qwen/Qwen3.5-9B --benchmark-version v1.2.2 \
      -s $SUITE $UT --logdir $LD >> $A/logs/cnq_dojo_${ARM}_${MODE}_$PORT.log 2>&1 &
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
