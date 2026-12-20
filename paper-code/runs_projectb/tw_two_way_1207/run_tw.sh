#!/bin/bash
# two-way neuron statistics (12-07): AgentDojo reader captures (ab_xfit.py cap) on project-b GPU 1 only.
# Qwen3.5-9B and Gemma-4-E4B-it in fp16 like the registered X22 / G4D captures; Qwen3.5-4B slack in bf16 like X20 (A4000).
set -u
L0=/home/project-b/LJW
W=$L0/agentbench2/tw
source $L0/agentbench2/ops/env_ab.sh
cd $W/ana
PY=$L0/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=1 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_FORBIDDEN_GPUS=0 PYTHONDONTWRITEBYTECODE=1
say() { echo "$(date '+%F %T') $*" >> $W/logs/chain.log; }
run() {
  tag=$1; shift
  [ -f $W/out/$tag.npz ] && { say "skip $tag"; return; }
  if nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q bf42d0ab; then say "GPU 1 has another process, stop before $tag"; exit 3; fi
  [ -f $W/STOP ] && { say "STOP"; exit 0; }
  say "start $tag"
  env "$@" nice -n 10 $PY ab_xfit.py cap $W/in/units_$tag.json $W/out/$tag.tmp.npz > $W/logs/$tag.log 2>&1 && mv $W/out/$tag.tmp.npz $W/out/$tag.npz && say "done $tag" || say "FAIL $tag rc=$?"
}
Q9="AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_NL=32"
G4="AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42"
Q4="AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_NL=32 AB_DTYPE=bf16"
run g4_banking $G4
run q9_banking $Q9
run q9_slack $Q9
run q9_travel $Q9
run q4_slack $Q4
say "ALL_DONE"
touch $W/ALL_DONE
