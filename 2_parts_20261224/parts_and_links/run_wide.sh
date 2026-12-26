#!/bin/bash
# wide experiment first, then the free-generation run goes on (rows are per block with fixed seeds, so nothing changes in it)
cd /workspace/cptn_1223
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
say() { echo "$(date -u +%H:%M:%S) $1" >> wide/wide.log; }
for i in $(seq 1 60); do [ "$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 500 ] && break; sleep 2; done
for try in 1 2; do
  if /venv/main/bin/python cptn_wide.py wide >> wide/wide.log 2>&1; then
    /venv/main/bin/python cptn_wide_report.py wide > wide/wide_report.txt 2>&1 && say WIDE_ALL_DONE || say WIDE_REPORT_FAILED
    break
  fi
  say "WIDE_FAILED try $try"
done
for i in $(seq 1 60); do [ "$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 500 ] && break; sleep 2; done
say "natgen goes on"
exec ./run_natgen.sh
