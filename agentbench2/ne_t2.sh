#!/bin/bash
# T2 first steps on one GPU, after dojo r3 has finished: attention sources (T2b) -> injection-removed upper bound (fold 0).
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python; LG=$A/logs/ne_t2.log
cd $A
export CUDA_VISIBLE_DEVICES=$1
until [ -f hn/dojo/r3_DONE ]; do sleep 30; done
echo "$(date '+%F %T') T2 start GPU $1" >> $LG
$V -u ab_ne.py attn > logs/ne_attn.log 2>&1; echo "$(date '+%F %T') attn rc=$?" >> $LG
$V -u ab_ne.py noinj 0 > logs/ne_noinj.log 2>&1; echo "$(date '+%F %T') noinj rc=$?" >> $LG
