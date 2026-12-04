#!/bin/bash
# T9v V4 worker on a vast box: bash t9v_worker.sh GPU SUFFIX PART [PLATFORM]
cd /home/project-b/LJW/agentbench2/ana
. /workspace/cross_env.sh
P=${4:-a4000}
CUDA_VISIBLE_DEVICES=$1 AB_PLATFORM=$P AB_ROWS_SUFFIX=_$2 AB_PART=$3 $PYX -u ab_t9v.py forkrun > logs/t9v4_$2.log 2>&1
echo "rc=$?" >> logs/t9v4_$2.log
