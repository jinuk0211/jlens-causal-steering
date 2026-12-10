#!/bin/bash
B=/home/project-b/LJW/agentbench2
A=$B/ana
LOG=$A/logs/chain_am_pre.log
source $B/ops/env_ab.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
cd $A
mv $A/logs/am_jlens.log $A/logs/am_jlens_guardfail.log
/home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_jlens.py am $A/am/units_pre.json $A/am/jlens > $A/logs/am_jlens.log 2>&1
rc=$?
echo "$(date '+%F %T') jlens (rerun) rc=$rc" >> $LOG
[ $rc -eq 0 ] && echo "$(date '+%F %T') CHAIN_AM_PRE_DONE" >> $LOG
