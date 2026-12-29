#!/bin/bash
# L9c third worker (PLAN.md Log 11-27 16:3x): when w0 has finished, GPU 0 takes seeds 20009-20011 (rows 12); w1 on GPU 2 re-reads
# the row files before each batch (ab_ne.py amwin), so it skips what w2 has written.
B=/home/project-b/LJW/agentbench2
A=$B/ana
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES=0
export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NE=$A/ne9
V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
LG=logs/l9_chain.log
until [ -f ne9/steer_am/l9t_DONE_w0 ] || [ -f L9_STOP ]; do sleep 60; done
[ -f L9_STOP ] && exit 0
until [ $(( $(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i 0) - $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0) )) -ge 29000 ] || [ -f L9_STOP ]; do sleep 60; done
echo "$(date '+%F %T') L9c worker w2 (GPU 0, rows 12, seeds 20009-20011)" >> $LG
AB_ROWS_SUFFIX=_w2 AB_SEED_OFF=20009 AB_SEEDS=3 AB_STEER_ROWS=12 exec $V -u ab_ne.py amwin l9t > logs/l9_amwin_w2.log 2>&1
