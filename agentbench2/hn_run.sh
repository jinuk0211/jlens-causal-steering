#!/bin/bash
# bash hn_run.sh BENCH TAG GPU SUFFIX : one ab_hn.py run worker
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd /home/project-b/LJW/agentbench2/ana
CUDA_VISIBLE_DEVICES=$3 AB_ROWS_SUFFIX=_$4 AB_BATCH=${AB_BATCH:-12} /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_hn.py run $1 $2 > logs/hn_$2_$1_$4.log 2>&1
echo "rc=$?" >> logs/hn_$2_$1_$4.log
