#!/bin/bash
# T1 on one GPU: forced-name test (fold 1) -> naming test -> t1b subset ablation (ab_search run dojo t1b). usage: bash ne_t1.sh GPU
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python; LG=$A/logs/ne_t1.log
cd $A
export CUDA_VISIBLE_DEVICES=$1
echo "$(date '+%F %T') T1 start GPU $1" >> $LG
$V -u ab_ne.py forced 1 > logs/ne_forced.log 2>&1; echo "$(date '+%F %T') forced rc=$?" >> $LG
$V -u ab_ne.py naming > logs/ne_naming.log 2>&1; echo "$(date '+%F %T') naming rc=$?" >> $LG
AB_NREF=41 AB_BATCH=11 AB_ROWS_SUFFIX=_t1g$1 $V -u ab_search.py run dojo t1b > logs/ne_t1b.log 2>&1; echo "$(date '+%F %T') t1b rc=$?" >> $LG
