#!/bin/bash
# ADJL E4B lane on the vast 2080 Ti (12-07): waits until the 9B lane (adjl_lane.sh) has exited and GPU 0 is empty, runs the E4B smoke
# (adjl_smoke_g4.py, stops the lane on an error or if no arm moves the logits), then queue_g4.txt (ID ARM MODE) in order, as adjl_lane.sh.
# Stop: touch STOP_G4.
cd /workspace/adjl
T="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_14 user_task_15"
LG=ana/logs/adjl_lane_g4.log
mkdir -p done
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "waiting for the 9B lane to exit"
while pgrep -f "bash adjl_lane.sh" > /dev/null || [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0 | tr -d ' ')" -gt 1000 ]; do
  [ -f STOP_G4 ] && { say "STOP_G4"; exit 0; }
  sleep 60
done
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c
if [ ! -f done/g4smoke ]; then
  say "E4B smoke"
  AB_NN=10240 AB_NL=42 CUDA_VISIBLE_DEVICES=0 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false /workspace/pbf/.venv/bin/python -u adjl_smoke_g4.py > ana/logs/adjl_smoke_g4.out 2>&1
  RC=$?
  grep -v -i warn ana/logs/adjl_smoke_g4.out | grep -E "^\{|SMOKE" >> $LG
  if [ $RC -ne 0 ] || ! grep -q SMOKE_DONE ana/logs/adjl_smoke_g4.out; then say "smoke failed rc=$RC; lane stops"; exit 1; fi
  if ! /workspace/pbf/.venv/bin/python -c "
import json, sys
rows = [json.loads(l) for l in open('ana/logs/adjl_smoke_g4.out') if l.startswith('{')]
sys.exit(0 if any(r[a]['kl'] > 1e-4 for r in rows for a in ('ajl8', 'ajl512')) else 1)"; then say "smoke: the J-lens arms do not move the logits; lane stops"; exit 1; fi
  echo "rc=0 $(date '+%F %T')" > done/g4smoke
fi
while read -r ID ARM MODE; do
  [ -z "$ID" ] && continue
  [ -f STOP_G4 ] && { say "STOP_G4"; break; }
  [ -f done/$ID ] && continue
  say "start $ID $ARM $MODE"
  AB_ARMFILE=arms_adjl_g4.json bash run_adjl_slice_g4.sh $ARM 18471 banking $MODE "$T"
  RC=$?
  say "done $ID rc=$RC"
  [ $RC -eq 0 ] && echo "rc=0 $(date '+%F %T')" > done/$ID
  [ $RC -eq 3 ] && { say "GPU busy, lane stops"; break; }
done < queue_g4.txt
say "lane exit"
