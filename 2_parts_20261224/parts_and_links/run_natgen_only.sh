#!/bin/bash
cd /workspace/cptn_1223
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
for r in 0 1 2 3; do
  /venv/main/bin/python cptn_natgen.py natsrc_cut.jsonl natgen.jsonl --per 3 --rep $r >> natgen.log 2>&1 || { echo "$(date -u +%H:%M:%S) NATGEN_FAILED rep $r" >> natgen.log; exit 1; }
done
echo "$(date -u +%H:%M:%S) NATGEN_ALL_DONE" >> natgen.log
