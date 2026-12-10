#!/bin/bash
B=/home/project-b/LJW/agentbench2; A=$B/ana
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd $A
AB_DIST=$A/smoke/distrib AB_SR=$A/smoke/search2 AB_NREFSTAT=3 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_search.py sets dojo > logs/smoke_sets2.log 2>&1 && echo SETS2_OK >> logs/smoke.log || echo SETS2_FAIL >> logs/smoke.log
