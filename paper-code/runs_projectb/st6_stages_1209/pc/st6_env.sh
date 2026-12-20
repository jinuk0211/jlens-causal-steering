#!/bin/bash
# st6 (Table 6 stage edits, 12-09): environment per model. usage: source st6_env.sh q4|g4 [a6000|a5000]
B=/home/project-b/LJW/agentbench2
S=$B/st6
source $B/ops/env_ab.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONDONTWRITEBYTECODE=1
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
M=$1
LANE=${2:-a6000}
if [ "$M" = q4 ]; then
  W=$B/ana
  export PB_DIR=$W/pb
  unset PB_MODEL PB_REV PB_NL PB_NN AB_MODEL AB_REV
  NEED=${ST6_NEED:-17000}; NSEQ=${ST6_NSEQ:-48}; WORKERS=${ST6_WORKERS:-32}
elif [ "$M" = g4 ]; then
  W=$B/pbg/ana
  if [ "$LANE" = a5000 ]; then export PB_DIR=$W/pbc; else export PB_DIR=$W/pb; fi
  export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
  export AB_MODEL=$PB_MODEL AB_REV=$PB_REV
  NEED=${ST6_NEED:-22900}; NSEQ=${ST6_NSEQ:-24}; WORKERS=${ST6_WORKERS:-24}
else
  echo "st6_env: model q4 or g4"; return 3
fi
export PB_A=$W
mkdir -p $S/logs $S/locks
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
st6_guard() {
  case "$1" in 3|4|5) ;; *) echo "st6: GPU $1 not allowed (3, 4, 5 only)"; return 3;; esac
  bash $B/ops/gpu_guard2.sh $1
}
