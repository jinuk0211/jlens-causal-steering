#!/bin/bash
# AMVF resume after the container restart (12:00 UTC 11-28, chain killed after the 10:36:49 batch, 180 rows kept).
# Only run -> report: prep/cap/sets/smoke are done. mode_run skips (cond, arm, seed) already in rows.jsonl, same seeds, same batch layout.
cd /home/project-b/LJW/agentbench2/ana
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080
PY=/workspace/venv/bin/python
echo "$(date '+%F %T') container restart 12:00:18 UTC killed run after 180 rows (last batch 10:36:49); resume run (no code change)" >> amvf/chain.log
echo "$(date '+%F %T') start run (resume)" >> amvf/chain.log
$PY -u am_vf.py run >> amvf/run.out 2>&1
rc=$?
echo "$(date '+%F %T') end run rc=$rc" >> amvf/chain.log
if [ $rc -eq 0 ] && [ -f amvf/RUN_DONE ]; then $PY am_vf.py report >> amvf/chain.log 2>&1; fi
echo "$(date '+%F %T') chain exit" >> amvf/chain.log
