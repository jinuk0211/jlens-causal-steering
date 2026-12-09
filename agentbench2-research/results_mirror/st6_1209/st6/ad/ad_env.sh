#!/bin/bash
# st6 AD (Table 6 stage edits on AgentDojo banking, 12-09): environment per model. usage: source ad_env.sh q4|g4
# Memory rule (parent 16:4x): a job starts only if the GPU keeps >= 4 GB free after the job's measured peak (NEED = peak + 4 GB), and
# 12 GB more while a parent st6 AM / PB capture (which grows) is on the GPU. reserve() waits for room WITHOUT the shared lock, then takes
# the lock only to re-check room, run the guard and start (the caller gives the lock back after the model loads, at most about 120 s).
# Peaks: q4 server 9.5 GB (HF Qwen3.5-4B bf16 servers hold 8.8 GB), g4 server 15 GB (measured 14.8 GB on banking requests),
# q4 capture 13 GB (commit rows only; the carry capture held 14.5 GB), g4 capture 20 GB.
B=/home/project-b/LJW/agentbench2
S=$B/st6/ad
A=$S/ana
source $B/ops/env_ab.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
DOJO=$B/.venv/bin/python
unset AB_NL AB_DTYPE AB_MODEL AB_REV AB_NN AB_EXTRA_GPUS
case "$1" in
  q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_PLATFORM=t2080 AB_DTYPE=bf16
      PEAK_SRV=9500; PEAK_CAP=13000 ;;
  g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_PLATFORM=t2080
      PEAK_SRV=15000; PEAK_CAP=20000 ;;
  *) echo "ad_env: model q4 or g4"; return 3 ;;
esac
NEED=$((PEAK_SRV + 4000)); NCAP=$((PEAK_CAP + 4000))
mkdir -p $S/logs $S/done $S/claims $S/runs $S/smoke
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
grow_on() {
  local u p
  u=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1)
  for p in $(nvidia-smi --query-compute-apps=pid,gpu_uuid --format=csv,noheader | grep "$u" | cut -d, -f1 | tr -d ' '); do
    tr '\0' ' ' < /proc/$p/cmdline 2> /dev/null | grep -q -E "st6_am[.]py|st6_pb[.]py capture" && { echo 1; return; }
  done
  echo 0
}
room() {
  local need=$2
  [ "$(grow_on $1)" = 1 ] && need=$((need + 12000))
  [ "$(free_mb $1)" -ge $need ]
}
ad_guard() {
  case "$1" in 3|5) ;; *) echo "st6 AD: GPU $1 not allowed (3 and 5 only, parent 16:5x)"; return 3;; esac
  AB_FORBIDDEN_GPUS=0,1,2 bash $B/ops/gpu_guard2.sh $1
}
reserve() {
  local g=$1 need=$2 lg=$3
  while true; do
    [ -e $S/STOP_AD ] && return 2
    room $g $need || { sleep 30; continue; }
    exec 8> $B/ana/cn/locks/gpu$g.lock
    flock 8
    [ -e $S/STOP_AD ] && { flock -u 8; exec 8>&-; return 2; }
    if room $g $need && ad_guard $g >> $lg 2>&1; then return 0; fi
    flock -u 8; exec 8>&-
    sleep 30
  done
}
release() { flock -u 8 2> /dev/null; exec 8>&-; }
