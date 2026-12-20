#!/bin/bash
# Replay-only run of an experiment whose arms file already exists (PB_PLAN.md 11-28 15:1x): bash pb_replay_only.sh GPU LANE PORT EXP
# Runs base_r, H1024, rH1024 of pb/arms_<EXP>.json on this lane (both set folds), then rreport EXP when both lanes finish. Stop file pb/STOP3.
G=$1; LANE=$2; PORT=$3; EXP=$4
STOPF=pb/STOP3
LG=/home/project-b/LJW/agentbench2/ana/pb/logs/replay_only_${EXP}_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "replay-only $EXP start"
replay_of $EXP
say "replay-only $EXP exit"
