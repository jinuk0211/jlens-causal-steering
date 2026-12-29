#!/bin/bash
# T8 on GPU $1: dense capture -> report (CPU) -> prefix resampling worker.
cd /home/project-b/LJW/agentbench2/ana
[ -f ne/AMDENSE_DONE ] || bash ne_one.sh $1 ne_amdense amdense
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
if [ -f ne/AMDENSE_DONE ]; then AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 setsid /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_ne.py amdense_report > logs/ne_amdense_report.log 2>&1 < /dev/null & fi
AB_FORK_T="0,512,1024,2048,256,768,1536,128" AB_ROWS_SUFFIX=_g$1 bash ne_one.sh $1 ne_amfork_g$1 amfork 8 8 6
