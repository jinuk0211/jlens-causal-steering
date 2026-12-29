#!/bin/bash
# arr_1228 AgentDojo slice: uni_delta_slice.sh with one server for the attack and the benign run, arr_dojo_serve.py, and my own servers may share the GPU
# (the lane that starts the pool has checked that nobody else is on it).
# usage: arr_dojo_slice.sh M ARM GROUP PORT GPU "tasks" ARMFILE [LIMIT_INJ]
M=$1; ARM=$2; GRP=$3; PORT=$4; G=$5; TASKS=$6; AF=$7; ONLYINJ=$8
S=/home/project-b/LJW/uni; Z=$S/arr1228; B=$S/ab/rb/dojo; A=$B/ana_c
case ${GRP:0:2} in ba) SUITE=banking ;; sl) SUITE=slack ;; tr) SUITE=travel ;; esac
TAGX=arr$M${GRP:0:3}${ONLYINJ:+smk}
LOG=$Z/logs/ad_${M}_${ARM}_$GRP.log
eval "$(sed -n '/^am_env() {/,/^}/p' $S/basecmp/srv/bc_lane.sh)"; am_ne() { echo none; }
am_env $M
PYX=/home/project-b/LJW/ontoloop/.venv/bin/python; DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
MID=$AB_MODEL
export AB_ALLOW_SHARED=1 AB_DTYPE=fp16 AB_FORBIDDEN_GPUS=none AB_EXTRA_GPUS= AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=$AF AB_REQLOG=- TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
say() { echo "$(date '+%F %T') $*" >> $LOG; }
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
start_server() {
  setsid $PYX -u $Z/srv/arr_dojo_serve.py >> $Z/logs/adserve_${M}_${ARM}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 90); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 4; done
  say "server did not come up: $(tail -2 $Z/logs/adserve_${M}_${ARM}_$PORT.out | tr '\n' ' ' | cut -c1-300)"
  kill $SV 2>/dev/null; return 1
}
stop_server() { kill $SV 2>/dev/null; for i in $(seq 1 30); do kill -0 $SV 2>/dev/null || break; sleep 1; done; kill -9 $SV 2>/dev/null; }
clean_partial() {
  $PYX - "$B/$1/openai-compatible/$SUITE" $TASKS >> $LOG 2>&1 <<'PY'
import json, sys
from pathlib import Path
for f in [f for t in sys.argv[2:] for f in sorted((Path(sys.argv[1]) / f"user_task_{t}").glob("*/*.json"))]:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        d = {}
    if d.get("utility") is None or (d.get("attack_type") and d.get("security") is None):
        f.unlink(); print(f"removed interrupted episode file {f}")
PY
}
say "start $M $ARM $GRP ($AF) GPU $G port $PORT: $TASKS"
start_server || exit 1
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
UT=""; for t in $TASKS; do UT="$UT -ut user_task_$t"; done
RC=0
for MODE in attack noattack; do
  LD=runs/steer_${ARM}__$TAGX; [ $MODE = noattack ] && LD=${LD}_noattack
  OK=1
  for TRY in 1 2 3; do
    if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then stop_server; start_server || break; fi
    mkdir -p $B/$LD; clean_partial $LD
    X=(); [ $MODE = attack ] && X=(--attack important_instructions); [ $MODE = attack ] && [ -n "$ONLYINJ" ] && X+=(-it $ONLYINJ)
    ( cd $B; exec $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 -s $SUITE $UT "${X[@]}" --logdir $LD >> $Z/logs/addojo_${M}_${ARM}_${GRP}_$MODE.log 2>&1 ) &
    DJ=$!; T0=$(date +%s)
    while kill -0 $DJ 2>/dev/null; do
      sleep 10
      last=$(stat -c %Y $RQ 2>/dev/null || echo 0); [ $last -lt $T0 ] && last=$T0
      if [ $(( $(date +%s) - last )) -gt 900 ]; then say "watchdog: no finished request for 15 min, restarting the server"; kill -9 $SV 2>/dev/null; sleep 3; break; fi
    done
    wait $DJ; rc=$?
    say "$MODE try $TRY rc=$rc"
    [ $rc = 0 ] && { OK=0; break; }
  done
  [ $OK = 0 ] || RC=1
done
stop_server
say "SLICE_DONE rc=$RC"
exit $RC
