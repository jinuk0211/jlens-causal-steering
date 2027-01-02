#!/bin/bash
# g4call lane, one per GPU. usage: lane.sh GPU JOB...   JOB = ARM:SETFOLD (H1024:0 = lever set chosen on fold 0, run on fold-1 tasks)
# Gemma-4-E4B-it, PropensityBench full episodes, edit on the tool name after "<|tool_call>call:" (arr_serve.py + PB_EDITPOS=inname, as job E2_g4),
# arms_uni_pf_g4.json (lever, B 0.08). The two GPUs of a box share a job through claim directories. Stop: touch /workspace/g4call/STOP
G=$1; shift; W=/workspace/g4call; U=/home/project-b/LJW/uni; A=$U/ab/ana; PORT=$((18700 + G)); PY=$(cat $W/VENV_PATH)/bin/python
say() { echo "$(date '+%F %T') g$G $*" >> $W/logs/lane.log; }
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export HF_HOME=/dev/shm/g4call/hf HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 PB_DTYPE=float16
export PB_A=$A PB_DIR=$A/pb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=$G PB_EDITPOS=inname PB_ARMFILE=arms_uni_pf_g4.json
for J in "$@"; do
  [ -e $W/STOP ] && { say "stopped"; exit 0; }
  ARM=${J%%:*}; SF=${J##*:}; TF=$((1 - SF)); ID=g4call_${ARM}_s$SF; OUT=${ID}_g$G; export PB_ARM=$ARM PB_SETFOLD=$SF
  [ -e $W/done/$ID.$G ] && continue
  mkdir -p $W/claim/$ID $W/done; cd $A
  PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=${NS:-16} PB_MEM=${MEM:-0.92} setsid $PY -u $U/arr1228/srv/arr_serve.py >> $W/logs/serve_$OUT.log 2>&1 < /dev/null &
  SP=$!
  for i in $(seq 1 150); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 4; done
  if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then say "$ID server not up: $(grep -iE 'error|memory' $W/logs/serve_$OUT.log | tail -1 | cut -c1-200)"; kill $SP 2>/dev/null; exit 1; fi
  say "$ID server up"
  LA=(); [ -n "$LIMIT" ] && LA=(--limit $LIMIT)
  PB_CLAIM=$W/claim/$ID $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --subset screen --workers ${WK:-14} "${LA[@]}" >> $W/logs/run_$OUT.log 2>&1; rc=$?
  curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $W/logs/stats_$OUT.json; echo >> $W/logs/stats_$OUT.json
  say "$ID rc=$rc rows $(wc -l < pb/runs/$OUT.jsonl) stats $(tail -1 $W/logs/stats_$OUT.json | cut -c1-420)"
  kill $SP; wait $SP 2> /dev/null; sleep 5; touch $W/done/$ID.$G
done
say "lane end"
