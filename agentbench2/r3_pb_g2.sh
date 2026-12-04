#!/bin/bash
# project-b GPU 2: ToolAlign contrast-2 selection after the capture, then the R3-TA2 replicate-2 lane.
cd /home/project-b/LJW/agentbench2/ana
source ../ops/env_ab.sh
until [ -e r3/TACAP2_DONE ]; do sleep 30; done
AB_PLATFORM=projectb /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_r3.py tasets2 > logs/r3_tasets2.log 2>&1
bash r3_ta2.sh 2 projectb "2" 12 260000
