#!/bin/bash
# Run experiments one after another on one lane (PB_PLAN.md 11-28 00:4x): bash pb_queue.sh WAIT_PID GPU LANE SHARD PORT WORKERS "EXP ..."
# Waits for the lane's current chain (WAIT_PID) to exit, then runs pb_chain3.sh for each EXP in turn. Stop file pb/STOP3.
cd /home/project-b/LJW/agentbench2/ana || exit 1
while kill -0 $1 2> /dev/null; do sleep 60; done
for EXP in $7; do
  [ -e pb/STOP3 ] && exit 0
  echo "$(date '+%F %T') pb_queue $3: starting $EXP" >> pb/logs/chain_next.log
  PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 bash pb_chain3.sh $2 $3 $4 2 $5 $EXP > /dev/null 2>&1 < /dev/null
  echo "$(date '+%F %T') pb_queue $3: $EXP exited rc=$?" >> pb/logs/chain_next.log
done
