#!/bin/bash
B=/home/project-b/LJW/agentbench2
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd $B/ana
/home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_tacap_gpu.py > fig_flow/ta_gpu_onset.log 2>&1
echo "rc=$?" >> fig_flow/ta_gpu_onset.log
