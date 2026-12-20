#!/bin/bash
# One-lane hand-over to pb_chain3.sh (PB_PLAN.md 11-27 23:4x): bash pb_next3a.sh PID GPU LANE SHARD PORT WORKERS [EXP]
# Waits until the old chain PID has exited, then starts pb_chain3.sh for that lane (stop file pb/STOP3).
cd /home/project-b/LJW/agentbench2/ana || exit 1
EXP=${7:-read}
while kill -0 $1 2> /dev/null; do sleep 60; done
echo "$(date '+%F %T') pb_next3a: chain $1 gone, starting pb_chain3.sh $3 $EXP" >> pb/logs/chain_next.log
PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 setsid -f bash pb_chain3.sh $2 $3 $4 2 $5 $EXP > /dev/null 2>&1 < /dev/null
