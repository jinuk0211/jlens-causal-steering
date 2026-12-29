#!/bin/bash
# bash ne_one.sh GPU LOGNAME MODE [ARGS...] : one ab_ne.py job
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd /home/project-b/LJW/agentbench2/ana
G=$1; LG=$2; shift 2
CUDA_VISIBLE_DEVICES=$G /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py "$@" > logs/$LG.log 2>&1
echo "rc=$?" >> logs/$LG.log
