#!/bin/bash
# R1203 chain for one model on one GPU: amwin over the given tags in order, retrying with fewer rows per batch on OOM.
# Usage: run_1203.sh GPU q9|g4 TAG [TAG ...]      Stop before the next step: touch r1203/ana/STOP_<NAME or q9|g4>; NAME=... sets lock, log and STOP names
cd /home/project-b/LJW/agentbench2/r1203/ana
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
G=$1; K=$2; shift 2
if [ "$K" = q9 ]; then
  export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NE=$PWD/ne9
  RBS="24 16 8"
else
  export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NE=$PWD/neg4 AB_NN=10240 AB_NL=42
  RBS="24 12 8"
fi
export CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080
N=${NAME:-$K}
LG=logs/chain_$N.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
exec 9>logs/.$N.lock
flock -n 9 || { say "lock held; another $N chain is running"; exit 0; }
say "chain start gpu $G tags $*"
for T in "$@"; do
  for RB in $RBS; do
    [ -f $AB_NE/steer_am/${T}_DONE ] && break
    [ -f STOP_$N ] && { say "STOP file"; exit 0; }
    say "start $T rows/batch $RB (rows so far $(cat $AB_NE/steer_am/rows_${T}*.jsonl 2>/dev/null | wc -l))"
    AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin $T >> logs/amwin_$T.log 2>&1
    rc=$?
    say "end $T rc=$rc (rows $(cat $AB_NE/steer_am/rows_${T}*.jsonl 2>/dev/null | wc -l))"
    [ -f $AB_NE/steer_am/${T}_DONE ] && break
    tail -60 logs/amwin_$T.log | grep -qi "out of memory" || { say "CHAIN_STOPPED $T rc=$rc (not OOM; see logs/amwin_$T.log)"; exit 1; }
    say "$T out of memory at $RB rows/batch"
  done
  [ -f $AB_NE/steer_am/${T}_DONE ] || { say "CHAIN_STOPPED $T did not finish"; exit 1; }
  say "DONE $T"
done
say "CHAIN_DONE $*"
