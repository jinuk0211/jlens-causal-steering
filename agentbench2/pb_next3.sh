#!/bin/bash
# Hand-over from pb_chain2.sh to pb_chain3.sh (PB_PLAN.md 11-27 23:4x): bash pb_next3.sh PID_A6000 PID_A5000 [EXP]
# Waits until both v2 chains have exited (they stop at pb/STOP after the base), then starts v3 (stop file pb/STOP3) on GPU 0 and GPU 2.
cd /home/project-b/LJW/agentbench2/ana || exit 1
EXP=${3:-read}
while kill -0 $1 2> /dev/null || kill -0 $2 2> /dev/null; do sleep 60; done
echo "$(date '+%F %T') pb_next3: v2 chains gone, starting pb_chain3.sh $EXP" >> pb/logs/chain_next.log
PB_WORKERS=32 PB_NSEQ=32 PB_MEM=0.90 setsid -f bash pb_chain3.sh 0 a6000 0 2 18300 $EXP > /dev/null 2>&1 < /dev/null
PB_WORKERS=8 PB_NSEQ=8 PB_MEM=0.90 setsid -f bash pb_chain3.sh 2 a5000 1 2 18301 $EXP > /dev/null 2>&1 < /dev/null
