#!/bin/bash
# bash t9d_worker.sh TAG GPU SUFFIX SEED_OFF NSEEDS ROWS : one amwin worker
cd /home/project-b/LJW/agentbench2/ana
AB_ROWS_SUFFIX=_$3 AB_SEED_OFF=$4 AB_SEEDS=$5 AB_STEER_ROWS=$6 bash ne_one.sh $2 ne_amwin_$1_$3 amwin $1
