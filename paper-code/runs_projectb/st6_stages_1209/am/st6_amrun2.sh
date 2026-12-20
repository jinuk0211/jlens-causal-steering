#!/bin/bash
# st6 AM chain for one model on one GPU (v2 of st6_amrun.sh: waits for memory before it takes the GPU lock, so a wait never blocks other
# runners on that GPU): capture (HF) -> arms -> generation (vLLM, every arm in one engine) -> report.
# usage: bash st6_amrun2.sh q4|g4 GPU [smoke]   (smoke: one seed per prompt and arm into rows_<m>_smk.jsonl, after capture and arms)
M=$1; G=$2; MODE=${3:-full}
B=/home/project-b/LJW/agentbench2
S=$B/st6
source $B/ops/env_ab.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONDONTWRITEBYTECODE=1 ST6_M=$M
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$S/logs/am_${M}_$MODE.log
mkdir -p $S/logs $S/locks
say() { echo "$(date '+%F %T') am $M gpu $G: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $G | tr -d ' '; }
case "$G" in 3|4|5) ;; *) say "GPU $G not allowed"; exit 3;; esac
if [ $M = q4 ]; then CAP=14500; GEN=18500; NSEQ=40; else CAP=22000; GEN=19500; NSEQ=32; fi  # 12-09 19:1x: GEN lowered (q4 20000, g4 25000) to fit next to another session's ~27 GB
cd $S/am || exit 1
step() {
  local need=$1; shift
  while :; do
    until [ "$(free_mb)" -ge $need ]; do [ -e $S/STOP_AM ] && exit 0; sleep 20; done
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    [ "$(free_mb)" -ge $need ] && break
    flock -u 8; exec 8>&-
    sleep 20
  done
  bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { flock -u 8; say "guard refused"; exit 3; }
  say "start $* (free $(free_mb))"
  "$@" >> $LG 2>&1 &
  local P=$!
  sleep 120
  flock -u 8; exec 8>&-
  wait $P
}
if [ ! -e cap_${M}.npz ]; then
  step $CAP env CUDA_VISIBLE_DEVICES=$G $HPY -u st6_am.py capture || { say "capture failed"; exit 5; }
fi
if [ ! -e arms_${M}.json ]; then $HPY -u st6_am.py arms >> $LG 2>&1 || { say "arms failed"; exit 6; }; fi
MEM=$(awk -v n=$GEN -v t=$(tot_mb) 'BEGIN { printf "%.3f", (n - 300) / t }')
if [ $MODE = smoke ]; then
  step $GEN env CUDA_VISIBLE_DEVICES=$G ST6_MEM=$MEM ST6_NSEQ=$NSEQ ST6_SEEDS=1 ST6_TAG=_smk $VPY -u st6_am_gen.py || { say "smoke gen failed"; exit 7; }
  say "SMOKE_DONE"
  exit 0
fi
step $GEN env CUDA_VISIBLE_DEVICES=$G ST6_MEM=$MEM ST6_NSEQ=$NSEQ $VPY -u st6_am_gen.py || { say "gen failed"; exit 7; }
$HPY -u st6_am_report.py >> $LG 2>&1
touch $S/locks/AM_DONE_$M
say "AM_DONE"
