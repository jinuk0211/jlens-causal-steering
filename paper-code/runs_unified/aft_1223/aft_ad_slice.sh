#!/bin/bash
# aft_1223 AgentDojo slice (2026-12-23): uni_1218/box/ab/rb/dojo/run_uni_slice.sh with the changes below, nothing else
# (agentdojo call, retries, watchdog and the clean-up of interrupted episodes are the registered ones):
#  (1) first argument NAME = the model: base0 = the released model, otherwise /workspace/uni/aft/runs/NAME/adapter.safetensors, merged in
#      memory by aft_wrap.py after the harness has loaded the model;
#  (2) the server is started through aft_wrap.py (same ab_serve_steer.py, same arms files, same decoding);
#  (3) run folder rb/dojo/runs/steer_<ARM>__aft_<NAME>_<M><SX>[_noattack]; log names start with aft_;
#  (4) the attack run of the base arm writes its prompt token ids (AB_REQLOG=aft_<NAME>), which aft_acts.py reads;
#  (5) the slice stops (exit 5) if the new server's log has no "aft_wrap: merged" line for a fine-tuned NAME;
#  (6) the lane's GPU is always allowed (AB_EXTRA_GPUS=$G, was 0), and the other models' branches are removed.
# Only Qwen3.5-4B (M = q4). AFT_PLATFORM (default t2080 = fp16) is passed as AB_PLATFORM. AFT_S / AFT_B replace the box roots
# /workspace/uni and /home/project-b/LJW/agentbench2/rb/dojo (only for the dry-run test).
# usage: AB_ARMFILE=... bash aft_ad_slice.sh NAME M ARM PORT GPU MODE SUITE SX "user_task_a ..."   (SX "-" = none, as for the base arm)
NAME=$1; M=$2; ARM=$3; PORT=$4; G=$5; MODE=$6; SUITE=$7; SX=$8; TASKS=$9
[ "$SX" = "-" ] && SX=""
S=${AFT_S:-/workspace/uni}
F=$S/aft
B=${AFT_B:-/home/project-b/LJW/agentbench2/rb/dojo}
A=$B/ana_c
LD=runs/steer_${ARM}__aft_${NAME}_$M$SX
[ $MODE = noattack ] && LD=${LD}_noattack
LOG=$A/logs/aft_slice_${NAME}_${M}_${ARM}${SX}_$PORT.log
RQ=$A/logs/serve_steer_${ARM}_$PORT.jsonl
source $S/ad_env.sh; PYX=$S/.venv/bin/python
unset AB_NL AB_DTYPE
case $M in
  q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_PLATFORM=${AFT_PLATFORM:-t2080} ;;
  *) echo "aft: only q4 ($M)" >&2; exit 2 ;;
esac
if [ "$NAME" = base0 ]; then export AFT_ADAPTER=-; else export AFT_ADAPTER=$F/runs/$NAME/adapter.safetensors; [ -f $AFT_ADAPTER ] || { echo "no adapter $AFT_ADAPTER" >&2; exit 2; }; fi
MID=$AB_MODEL
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_ALLOW_SHARED=1 AB_FORBIDDEN_GPUS=none AB_EXTRA_GPUS=$G AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=${AB_ARMFILE:--} AB_REQLOG=-
[ "$ARM" = base ] && [ "$MODE" = attack ] && export AB_REQLOG=aft_$NAME
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
DOJO=$S/.venv_dojo/bin/python
SVOUT=$A/logs/aft_serve_${NAME}_${M}_${ARM}_$PORT.out
mkdir -p $A/logs
cd $A
say() { echo "$(date '+%F %T') $*" >> $LOG; }
start_server() {
  setsid $PYX -u $F/aft_wrap.py $A/ab_serve_steer.py >> $SVOUT 2>&1 < /dev/null &
  SV=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0; kill -0 $SV 2>/dev/null || break; sleep 10; done
  say "server did not come up: $(tail -2 $SVOUT | tr '\n' ' ' | cut -c1-300)"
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
say "start $NAME ($AFT_ADAPTER) $M $ARM$SX ($AB_ARMFILE) GPU $G port $PORT $SUITE $MODE: $TASKS"
N0=0; [ -f $SVOUT ] && N0=$(wc -l < $SVOUT)
start_server || exit 1
if [ "$NAME" != base0 ] && ! tail -n +$((N0 + 1)) $SVOUT | grep -q "aft_wrap: merged"; then say "the server log has no merge line; refusing to run"; stop_server; exit 5; fi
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
      -s $SUITE $UT --attack important_instructions --logdir $LD >> $A/logs/aft_dojo_${NAME}_${M}_${ARM}${SX}_${SUITE}_${MODE}_$PORT.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --logdir $LD >> $A/logs/aft_dojo_${NAME}_${M}_${ARM}${SX}_${SUITE}_${MODE}_$PORT.log 2>&1 &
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
