#!/bin/bash
# AMGR chain on the 2080 Ti box: prep -> cap -> sets -> smoke -> run -> report. Each stage runs once (its DONE line in amgr.log);
# a failed stage stops the chain. Stop the run between batches with: touch /home/project-b/LJW/agentbench2/ana/amgr/STOP
cd /home/project-b/LJW/agentbench2/ana
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080
PY=/workspace/venv/bin/python
mkdir -p amgr
step() {
  local m=$1 tag=$2
  if grep -q "$tag" amgr/amgr.log 2>/dev/null; then echo "$(date '+%F %T') skip $m (done)" >> amgr/chain.log; return 0; fi
  echo "$(date '+%F %T') start $m" >> amgr/chain.log
  $PY -u am_gr.py $m >> amgr/$m.out 2>&1
  local rc=$?
  echo "$(date '+%F %T') end $m rc=$rc" >> amgr/chain.log
  return $rc
}
step prep PREP_DONE && step cap CAP_DONE && step sets SETS_DONE && step smoke SMOKE_OK && step run RUN_DONE && $PY am_gr.py report >> amgr/chain.log 2>&1
echo "$(date '+%F %T') chain exit" >> amgr/chain.log
