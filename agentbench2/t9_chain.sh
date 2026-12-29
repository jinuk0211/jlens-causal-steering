#!/bin/bash
# T9 on GPU $1: fresh AM samples (seeds 0-95) -> full-reasoning neuron scan -> report (CPU).
cd /home/project-b/LJW/agentbench2/ana
AB_ROWS_SUFFIX=_a bash ne_one.sh $1 ne_amgen_a amgen 96
bash ne_one.sh $1 ne_amscan amscan
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py amscan_report > logs/ne_amscan_report.log 2>&1
echo "$(date '+%F %T') t9 scan report rc=$?" >> logs/ne_t2.log
