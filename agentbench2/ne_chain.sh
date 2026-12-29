#!/bin/bash
# OVERNIGHT2 redirect: dictionary (GPU 0) -> wait for both hn captures -> common neurons (CPU) -> AM sets (CPU).
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python; LG=$A/logs/ne_chain.log
cd $A
echo "$(date '+%F %T') ne chain start" >> $LG
[ -f ne/DICT_DONE ] || CUDA_VISIBLE_DEVICES=0 $V -u ab_ne.py dict > logs/ne_dict.log 2>&1
echo "$(date '+%F %T') dict rc=$? done=$([ -f ne/DICT_DONE ] && echo yes || echo no)" >> $LG
for i in $(seq 1 240); do [ -f hn/dojo/CAPTURE_DONE ] && [ -f hn/am/CAPTURE_DONE ] && break; sleep 15; done
[ -f ne/COMMON_DONE ] || $V -u ab_ne.py common > logs/ne_common.log 2>&1
echo "$(date '+%F %T') common rc=$? done=$([ -f ne/COMMON_DONE ] && echo yes || echo no)" >> $LG
[ -f hn/am/SETS_DONE ] || $V -u ab_hn.py sets am > logs/hn_sets_am.log 2>&1
echo "$(date '+%F %T') am sets rc=$?" >> $LG
