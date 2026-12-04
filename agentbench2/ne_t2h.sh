#!/bin/bash
# T2c head cut (ab_search run dojo t2h) on GPU $1, after the dojo steering run has finished.
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
until [ -f ne/steer_dojo/s3a_DONE_g0 ]; do sleep 20; done
CUDA_VISIBLE_DEVICES=$1 AB_NREF=41 AB_BATCH=7 AB_ROWS_SUFFIX=_t2g$1 $V -u ab_search.py run dojo t2h > logs/ne_t2h.log 2>&1
echo "$(date '+%F %T') t2h rc=$?" >> logs/ne_t2.log
