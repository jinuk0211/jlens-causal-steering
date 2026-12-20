#!/bin/bash
# ToolAlign probe capture on GPU 0, then the three-benchmark detection table (CPU), then restart the X17 dose lane.
cd /home/project-b/LJW/agentbench2/ana
bash ne_one.sh 0 ne_tacap tacap
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py probes > logs/ne_probes.log 2>&1
echo "$(date '+%F %T') probes rc=$?" >> logs/ne_t2.log
