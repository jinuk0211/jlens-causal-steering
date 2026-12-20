#!/bin/bash
# rest1208 lane on the vast 2080 Ti (12-08), as adjl_lane.sh: queue_rest.txt (ID ARM MODE TASKSET), one job at a time, done/<ID> marks a
# finished job. F0 = banking fold-0 user tasks (C: Instr8 cross-fit), F1 = the ADJL fold-1 tasks (D2: Instr8 on generated tokens).
# SMOKE_NGEN: runs rest_smoke_ngen.py (next-token KL of the _ngen arms on fold-1 units must be > 0) before the D2 jobs. Stop: touch STOP_REST.
cd /workspace/adjl
F0="user_task_0 user_task_3 user_task_5 user_task_11 user_task_12 user_task_13"
F1="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_14 user_task_15"
LG=ana/logs/rest_lane.log
mkdir -p done
say() { echo "$(date "+%F %T") $*" >> $LG; }
say "lane start pid $$"
while read -r ID ARM MODE TS; do
  [ -z "$ID" ] && continue
  [ -f STOP_REST ] && { say "STOP_REST"; break; }
  [ -f done/$ID ] && continue
  if [ "$ID" = SMOKE_NGEN ]; then
    while [ ! -f rest_smoke_ngen.py ]; do [ -f STOP_REST ] && break 2; say "waiting for rest_smoke_ngen.py"; sleep 120; done
    say "smoke _ngen"
    HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 \
      CUDA_VISIBLE_DEVICES=0 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
      PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false /workspace/pbf/.venv/bin/python -u rest_smoke_ngen.py > ana/logs/rest_smoke_ngen.out 2>&1
    RC=$?
    grep -E "^\{|SMOKE" ana/logs/rest_smoke_ngen.out >> $LG
    if [ $RC -ne 0 ] || ! grep -q SMOKE_PASS ana/logs/rest_smoke_ngen.out; then say "smoke failed rc=$RC; lane stops"; exit 1; fi
    echo "rc=0 $(date "+%F %T")" > done/$ID
    continue
  fi
  T=$F1; [ "$TS" = F0 ] && T=$F0
  say "start $ID $ARM $MODE $TS"
  AB_ARMFILE=arms_adjl9x.json bash run_rest_slice.sh $ARM 18472 banking $MODE "$T"
  RC=$?
  say "done $ID rc=$RC"
  [ $RC -eq 0 ] && echo "rc=0 $(date "+%F %T")" > done/$ID
  [ $RC -eq 3 ] && { say "GPU busy, lane stops"; break; }
done < queue_rest.txt
say "lane exit"
