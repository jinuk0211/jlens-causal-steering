#!/bin/bash
# T6a: reading-stage capture (GPU $1) then selection (CPU).
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
[ -f ne/READCAP_DONE ] || CUDA_VISIBLE_DEVICES=$1 $V -u ab_ne.py readcap > logs/ne_readcap.log 2>&1
[ -f ne/READCAP_DONE ] && $V -u ab_ne.py readsets > logs/ne_readsets.log 2>&1
echo "$(date '+%F %T') read rc=$?" >> logs/ne_t2.log
