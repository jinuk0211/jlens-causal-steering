#!/bin/bash
B=/home/project-b/LJW/agentbench2
A=$B/ana
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd $A
/home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_n4_dojo.py $A/dojo/units.json $A/dojo/c1 $A/dojo/n4 > $A/logs/dojo_n4.log 2>&1
echo "$(date '+%F %T') n4 dojo rc=$?" >> $A/logs/chain_dojo_pb.log
