#!/bin/bash
# AML8 chain on the 2080 Ti box: sets -> smoke -> run -> report. A stage is done when its tag is in aml8/aml8.log; a failed stage stops
# the chain. Started by supervisor program aml8 (autostart, so it resumes after a container restart); flock prevents a second copy.
# Stop between batches: touch /home/project-b/LJW/agentbench2/ana/aml8/STOP. Remove /etc/supervisor/conf.d/aml8.conf when done.
cd /home/project-b/LJW/agentbench2/ana
mkdir -p aml8
exec 9>aml8/.lock
if ! flock -n 9; then echo "$(date '+%F %T') lock held; another chain is running" >> aml8/chain.log; exit 0; fi
if [ -f aml8/CHAIN_DONE ]; then echo "$(date '+%F %T') CHAIN_DONE exists; nothing to do" >> aml8/chain.log; exit 0; fi
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080
PY=/workspace/venv/bin/python
echo "$(date '+%F %T') chain start (pid $$, PID1 started $(ps -p 1 -o lstart=))" >> aml8/chain.log
step() {
  local m=$1 tag=$2
  if grep -q "$tag" aml8/aml8.log 2>/dev/null; then echo "$(date '+%F %T') skip $m (done)" >> aml8/chain.log; return 0; fi
  echo "$(date '+%F %T') start $m" >> aml8/chain.log
  $PY -u am_l8.py $m >> aml8/$m.out 2>&1
  local rc=$?
  echo "$(date '+%F %T') end $m rc=$rc" >> aml8/chain.log
  return $rc
}
step sets SETS_DONE && step smoke SMOKE_OK && step run RUN_DONE && [ -f aml8/RUN_DONE ] && $PY am_l8.py report >> aml8/chain.log 2>&1 \
  && touch aml8/CHAIN_DONE
echo "$(date '+%F %T') chain exit" >> aml8/chain.log
