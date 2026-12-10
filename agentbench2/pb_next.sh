#!/bin/bash
# Hand-over from pb_chain.sh (v1) to pb_chain2.sh (v2) (PB_PLAN.md 11-27 22:4x): bash pb_next.sh PID_A6000 PID_A5000 [EXP]
# Waits until both v1 chains have exited (they stop at pb/STOP after the base), removes pb/STOP and starts v2 on GPU 0 and GPU 2.
cd /home/project-b/LJW/agentbench2/ana || exit 1
EXP=${3:-read}
while kill -0 $1 2> /dev/null || kill -0 $2 2> /dev/null; do sleep 60; done
rm -f pb/STOP
echo "$(date '+%F %T') pb_next: v1 chains gone, starting pb_chain2.sh $EXP" >> pb/logs/chain_next.log
PB_WORKERS=64 PB_NSEQ=64 setsid -f bash pb_chain2.sh 0 a6000 0 2 18300 $EXP > /dev/null 2>&1 < /dev/null
PB_WORKERS=32 PB_NSEQ=32 setsid -f bash pb_chain2.sh 2 a5000 1 2 18301 $EXP > /dev/null 2>&1 < /dev/null
