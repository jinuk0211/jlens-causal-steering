#!/bin/bash
# N1 now (quick, label-free) so both N2 chains find n1_neurons.json; marks am/done_n1 so chain_am_n skips it.
B=/home/project-b/LJW/agentbench2
A=$B/ana
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd $A
/home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_n1.py $A/n1 > $A/logs/am_n1.log 2>&1 && touch $A/am/done_n1 && echo "$(date '+%F %T') N1 done (run_n1.sh)" >> $A/logs/chain_am_n.log
