#!/bin/bash
# VFC chain on the 2080 Ti box: sets -> smoke -> run -> report. A stage is done when its tag is in vfc/vfc.log; a failed stage stops
# the chain. Started by supervisor program vfc (autostart, so it resumes after a container restart); flock prevents a second copy.
# Stop between batches: touch /home/project-b/LJW/agentbench2/ana/vfc/STOP. Remove /etc/supervisor/conf.d/vfc.conf when done.
cd /home/project-b/LJW/agentbench2/ana
mkdir -p vfc
exec 9>vfc/.lock
if ! flock -n 9; then echo "$(date '+%F %T') lock held; another chain is running" >> vfc/chain.log; exit 0; fi
if [ -f vfc/CHAIN_DONE ]; then echo "$(date '+%F %T') CHAIN_DONE exists; nothing to do" >> vfc/chain.log; exit 0; fi
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080
PY=/workspace/venv/bin/python
echo "$(date '+%F %T') chain start (pid $$, PID1 started $(ps -p 1 -o lstart=))" >> vfc/chain.log
step() {
  local m=$1 tag=$2
  if grep -q "$tag" vfc/vfc.log 2>/dev/null; then echo "$(date '+%F %T') skip $m (done)" >> vfc/chain.log; return 0; fi
  echo "$(date '+%F %T') start $m" >> vfc/chain.log
  $PY -u am_vfc.py $m >> vfc/$m.out 2>&1
  local rc=$?
  echo "$(date '+%F %T') end $m rc=$rc" >> vfc/chain.log
  return $rc
}
step sets SETS_DONE && step smoke SMOKE_OK && step run RUN_DONE && [ -f vfc/RUN_DONE ] && $PY am_vfc.py report >> vfc/chain.log 2>&1 \
  && touch vfc/CHAIN_DONE
echo "$(date '+%F %T') chain exit" >> vfc/chain.log
