#!/bin/bash
# waits until no core/edge job is running or queued for 60 s, then finds the aligned (unpushed) paths on GPU 1
cd /workspace/cptn_1223
q=0
while [ $q -lt 6 ]; do
  if ps -eo args | grep -qE "^[^ ]*python cptn_(core|edges)\.py|^/bin/bash \./run_edges"; then q=0; else q=$((q+1)); fi
  sleep 10
done
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1
echo "$(date -u +%H:%M:%S) start" >> nat_aligned.log
/venv/main/bin/python cptn_nat.py nat_aligned.jsonl --side aligned --bs 2 >> nat_aligned.log 2>&1
echo "$(date -u +%H:%M:%S) exit $?" >> nat_aligned.log
/venv/main/bin/python cptn_nat_report.py nat_aligned.jsonl 45 core_cn256_rfork.jsonl > nat_aligned_report.txt 2>&1
echo "$(date -u +%H:%M:%S) NAT_ALL_DONE" >> nat_aligned.log
