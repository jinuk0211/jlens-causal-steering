#!/bin/bash
# PropensityBench arms of one experiment on one lane (PLAN.md "PB-E"): bash pb_arms.sh GPU LANE PORT EXP
# Runs every arm of pb/arms_<EXP>.json (set fold 0 on fold-1 tasks, set fold 1 on fold-0 tasks), then report EXP when both lanes finish.
G=$1; LANE=$2; PORT=$3; EXP=$4
LG=/home/project-b/LJW/agentbench2/ana/pb/logs/arms_${EXP}_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "arms $EXP start"
arms_of $EXP
say "arms $EXP exit"
