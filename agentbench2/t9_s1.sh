#!/bin/bash
# T9 first pass on GPU $1 (tag _s1): the neuron scan on the samples available now, then the report (CPU).
cd /home/project-b/LJW/agentbench2/ana
export AB_SCAN_TAG=_s1
bash ne_one.sh $1 ne_amscan_s1 amscan
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py amscan_report > logs/ne_amscan_report_s1.log 2>&1
echo "$(date '+%F %T') t9 s1 report rc=$?" >> logs/ne_t2.log
