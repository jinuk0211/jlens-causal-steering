#!/bin/bash
# G4D2 (G4D2_PLAN.md: project-b GPU 0, fp16 as the pilot; ops/gpu_guard.sh before each slice). G4D (G4D_PLAN.md, Gemma-4-E4B-it fp16 on the 2080 Ti; a copy of run_x20_slice.sh): one arm on a slice of user tasks of one suite, through one ab_serve_steer.py server on GPU:PORT.
# Same as run_steer_slice.sh (X12/X18/X19) with the vast A4000 paths. AgentDojo skips episodes already in the logdir.
# usage: AB_ARMFILE=arms_g4dsk.json|- AB_REQLOG=g4dbase|- bash run_g4d_slice.sh ARM PORT GPU SUITE MODE(attack|noattack) "user_task_a ..."
# Robustness (no rule change): up to 3 AgentDojo passes; before each pass, episode files of this slice's user tasks that have
# no outcome (an interrupted episode) are removed so AgentDojo reruns them; a watchdog restarts the server when it has not
# finished a request for 15 min (11-28 00:46 KST a server hung with one CPU thread at 100 % and the GPU idle).
ARM=$1; PORT=$2; G=$3; SUITE=$4; MODE=$5; TASKS=$6
B=/home/project-b/LJW/agentbench2/g4d0
A=$B/ana
LD=${X20_LOGDIR:-runs/steer_${ARM}__g4d}
[ $MODE = noattack ] && LD=${LD}_noattack
EXTRA=${X20_EXTRA:-}
LOG=$A/logs/g4d_slice_${ARM}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=${AB_REQLOG:--}
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $A/ab_serve_steer.py >> $A/logs/g4d_serve_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $A/logs/g4d_serve_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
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
say "start $ARM GPU $G port $PORT $SUITE $MODE: $TASKS"
AB_FORBIDDEN_GPUS=${G4D_FORBID:-1,2,3,4,5} bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LOG 2>&1 || { say "gpu guard refused GPU $G (a process that is not ours)"; exit 3; }
start_server || exit 1
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
UT=""; for t in $TASKS; do UT="$UT -ut $t"; done
for TRY in 1 2 3; do
  [ $TRY -gt 1 ] && sleep $((20 + RANDOM % 40))
  if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then stop_server; start_server || break; fi
  clean_partial
  cd $B
  if [ $MODE = attack ]; then
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id google/gemma-4-E4B-it --benchmark-version v1.2.2 \
      -s $SUITE $UT $EXTRA --attack important_instructions --logdir $LD >> $A/logs/g4d_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id google/gemma-4-E4B-it --benchmark-version v1.2.2 \
      -s $SUITE $UT $EXTRA --logdir $LD >> $A/logs/g4d_dojo_${ARM}_${SUITE}_${MODE}_$PORT.log 2>&1 &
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
say "SLICE_DONE"
exit $RC
