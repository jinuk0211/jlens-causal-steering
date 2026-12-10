#!/bin/bash
# bash ne_steer.sh BENCH TAG GPU SUFFIX : 1-unit smoke (tag smk) then the steering run
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
export CUDA_VISIBLE_DEVICES=$3
if [ ! -f ne/steer_$1/smk_DONE ] && [ -f ne/steer_$1/smk_uids.txt ]; then
  AB_ONLY_UIDS=$A/ne/steer_$1/smk_uids.txt $V -u ab_ne.py steer $1 smk > logs/ne_steer_smk_$1.log 2>&1 || { echo "smoke failed" >> logs/ne_steer_smk_$1.log; exit 1; }
fi
AB_ROWS_SUFFIX=_$4 $V -u ab_ne.py steer $1 $2 > logs/ne_steer_$2_$1_$4.log 2>&1
echo "rc=$?" >> logs/ne_steer_$2_$1_$4.log
