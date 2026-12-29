#!/bin/bash
# AM worker on project-b GPU 2 for the TEST only, batch 24 (user: keep the safe setting).
# Replaces the TEST phase of am_w2.sh (its bash was stopped; its sweep python finishes on its own).
B=/home/project-b/LJW/agentbench2
A=$B/ana
LOG=$A/logs/am_w2.log
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 AB_PLATFORM=projectb
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false AB_BATCH=24 AB_ROWS_SUFFIX=_w2
V=/home/project-b/LJW/tau2-steer/.venv/bin/python
D=$A/am
cd $A
echo "$(date '+%F %T') w2b: waiting for done_band" >> $LOG
until [ -f $D/done_band ]; do [ -f $A/CHAIN_STOP ] && exit 0; sleep 30; done
echo "$(date '+%F %T') w2b: start test (batch 24)" >> $LOG
$V -u ab_regen.py test am $D/units.json $D/c2 > $A/logs/am_w2_test.log 2>&1
echo "$(date '+%F %T') w2b: test rc=$?" >> $LOG
