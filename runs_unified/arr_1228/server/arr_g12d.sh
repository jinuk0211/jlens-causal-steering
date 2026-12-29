#!/bin/bash
# arr_1228 E7 on GPU $1: g12am_job.sh's test step for tag g12d (same code, environment and platform as the stored 12B rows)
G=$1; Z=/home/project-b/LJW/uni/arr1228
cd /home/project-b/LJW/agentbench2/g12/ana
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=g12 AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014b231474fa7212dbb48a762566c2b255d AB_NE=$PWD/ne12
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
for RB in 24 16 8; do
  AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin g12d >> $Z/logs/am_E7_g12.log 2>&1
  [ -f ne12/steer_am/g12d_DONE ] && exit 0
  tail -60 $Z/logs/am_E7_g12.log | grep -qi "out of memory" || exit 3
done
exit 4
