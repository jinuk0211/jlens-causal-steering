#!/bin/bash
# CROSS AM worker on a vast box (CROSS.md): bash a4_worker.sh TAG GPU SUFFIX SEED_OFF NSEEDS ROWS [PLATFORM]
cd /home/project-b/LJW/agentbench2/ana
. /workspace/cross_env.sh
P=${7:-a4000}
CUDA_VISIBLE_DEVICES=$2 AB_PLATFORM=$P AB_ROWS_SUFFIX=_$3 AB_SEED_OFF=$4 AB_SEEDS=$5 AB_STEER_ROWS=$6 $PYX -u ab_ne.py amwin $1 > logs/ne_amwin_$1_$3.log 2>&1
echo "rc=$?" >> logs/ne_amwin_$1_$3.log
