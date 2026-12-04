#!/bin/bash
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd /home/project-b/LJW/agentbench2/ana
CUDA_VISIBLE_DEVICES=$1 AB_SMOKE=1 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_hn.py capture $2 > logs/hn_smoke_$2.log 2>&1
echo "rc=$?" >> logs/hn_smoke_$2.log
