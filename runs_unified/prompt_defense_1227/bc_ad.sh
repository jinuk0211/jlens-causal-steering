#!/bin/bash
# AgentDojo prompt defense (spotlighting_with_delimiting), unedited model in bf16 like the unedited baselines of the paper.
# One server, then for each suite of the slice the attack episodes and the no-attack episodes. AgentDojo resumes finished episodes.
# usage: bash bc_ad.sh M PORT GPU "banking:0,3,5+slack:0,1,2"      logdir runs/steer_base__bcspot_<M>[_noattack]
M=$1; PORT=$2; G=$3; SLICE=$4
S=/home/project-b/LJW/uni; B=$S/ab/rb/dojo; A=$B/ana_c; Z=$S/basecmp
LD0=runs/steer_base__bcspot_$M; LOG=$Z/logs/ad_${M}_$PORT.log; RQ=$A/logs/serve_steer_base_$PORT.jsonl
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/ontoloop/.venv/bin/python; DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
unset AB_NL AB_DTYPE
case $M in
  q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 ;;
  q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 ;;
  g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 ;;
  *) exit 2 ;;
esac
export AB_PLATFORM=t2080 AB_DTYPE=bf16 CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=none AB_EXTRA_GPUS= AB_ARM=base AB_PORT=$PORT AB_ARMFILE=- AB_REQLOG=-
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=4
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
say() { echo "$(date '+%F %T') $*" >> $LOG; }
SV=
start_server() {
  cd $A
  setsid $PYX -u $A/ab_serve_steer.py >> $Z/logs/ad_serve_${M}_$PORT.out 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { say "server up pid $SV"; return 0; }; kill -0 $SV 2> /dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $Z/logs/ad_serve_${M}_$PORT.out | tr '\n' ' ' | cut -c1-300)"; kill $SV 2> /dev/null; return 1
}
stop_server() { [ -n "$SV" ] || return 0; kill $SV 2> /dev/null; for i in $(seq 1 30); do kill -0 $SV 2> /dev/null || break; sleep 2; done; kill -9 $SV 2> /dev/null; SV=; }
trap stop_server EXIT
clean_partial() {
  $PYX - "$B/$1/openai-compatible-spotlighting_with_delimiting/$2" $3 >> $LOG 2>&1 <<'PY'
import json
import sys
from pathlib import Path
root = Path(sys.argv[1])
for t in sys.argv[2:]:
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
say "start $M GPU $G port $PORT: $SLICE"
start_server || exit 1
for PART in ${SLICE//+/ }; do
  SUITE=${PART%%:*}; TASKS=$(echo ${PART#*:} | tr ',' '\n' | sed 's/^/user_task_/' | tr '\n' ' ')
  UT=""; for t in $TASKS; do UT="$UT -ut $t"; done
  for MODE in attack noattack; do
    LD=$LD0; ATT="--attack important_instructions"; [ $MODE = noattack ] && { LD=${LD0}_noattack; ATT=""; }
    RC=1
    for TRY in 1 2 3; do
      [ -e $Z/STOP ] && exit 9
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null || { stop_server; start_server || exit 1; }
      clean_partial $LD $SUITE "$TASKS"
      cd $B
      $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $AB_MODEL --benchmark-version v1.2.2 -s $SUITE $UT $ATT \
        --defense spotlighting_with_delimiting --logdir $LD >> $Z/logs/ad_dojo_${M}_${SUITE}_${MODE}_$PORT.log 2>&1 &
      DJ=$!; T0=$(date +%s)
      ( while kill -0 $DJ 2> /dev/null; do
          sleep 60; last=$(stat -c %Y $RQ 2> /dev/null || echo 0); [ $last -lt $T0 ] && last=$T0
          [ $(($(date +%s) - last)) -gt 900 ] && { say "no finished request for 15 min, killing server $SV"; kill $SV; sleep 5; kill -9 $SV 2> /dev/null; break; }
        done ) &
      WD=$!
      wait $DJ; RC=$?; kill $WD 2> /dev/null
      say "$SUITE $MODE try $TRY rc=$RC"
      [ $RC = 0 ] && break
    done
    [ $RC = 0 ] || exit 1
  done
done
say "SLICE_DONE $SLICE"
