#!/bin/bash
# T6b on GPU $1: 1-unit smoke (tag smk6), then s6a (attacked prompts) and s6ac (injection removed) in parallel.
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
export CUDA_VISIBLE_DEVICES=$1 AB_NREF=41
AB_ONLY_UIDS=$A/ne/steer_dojo/smk_uids.txt $V -u ab_ne.py steer dojo smk6 > logs/ne_steer_smk6.log 2>&1 || { echo "smoke failed" >> logs/ne_steer_smk6.log; exit 1; }
AB_ROWS_SUFFIX=_g$1 setsid $V -u ab_ne.py steer dojo s6a > logs/ne_steer_s6a.log 2>&1 < /dev/null &
sleep 60
AB_ROWS_SUFFIX=_g$1 setsid $V -u ab_ne.py steer dojo s6ac > logs/ne_steer_s6ac.log 2>&1 < /dev/null &
wait
echo "$(date '+%F %T') t6b rc=$?" >> logs/ne_t2.log
