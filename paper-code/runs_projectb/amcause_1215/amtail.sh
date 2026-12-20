#!/bin/bash
# amcause_1215 tail capture lane: bash amtail.sh GPU MODEL... (GPUs 1 and 2 only; lock ana/cn/locks/gpu<G>.lock; models run in order)
G=$1; shift
case $G in 1|2) ;; *) echo "GPU $G not allowed (1 or 2 only)"; exit 2 ;; esac
B=/home/project-b/LJW/agentbench2
R=$B/amcause_1215
source $B/ops/env_ab.sh
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
exec 8> $B/ana/cn/locks/gpu$G.lock
flock 8
cd $B/cn2/ana
for M in "$@"; do
  [ -e $R/out/TAIL_DONE_$M ] && continue
  [ -e $R/STOP ] && break
  case $M in
    q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a; unset AB_NE AB_NN AB_NL ;;
    q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NE=$B/cn2/ana/ne9; unset AB_NN AB_NL ;;
    g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NE=$B/cn2/ana/neg4 AB_NN=10240 AB_NL=42 ;;
  esac
  echo "$(date '+%F %T') gpu $G start $M" >> $R/logs/lanes.log
  $PYX -u $R/code/amtail.py $M >> $R/logs/tail_$M.log 2>&1
  echo "$(date '+%F %T') gpu $G end $M rc=$?" >> $R/logs/lanes.log
done
flock -u 8
