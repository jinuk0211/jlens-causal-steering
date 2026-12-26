#!/bin/bash
# after the aligned run: which tokens the core heads read (GPU 1), then release GPU 1 for the queued core/edge jobs of the other session
cd /workspace/cptn_1223
while ps -eo args | grep -q "^/bin/bash \./run_nat_after"; do sleep 5; done
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1
if grep -q "NAT_DONE" nat_aligned.log; then
  /venv/main/bin/python cptn_nat_src.py nat_aligned.jsonl nat_aligned_src.jsonl --side aligned > nat_aligned_src.log 2>&1
  echo "$(date -u +%H:%M:%S) exit $?" >> nat_aligned_src.log
  /venv/main/bin/python cptn_nat_edges.py nat_aligned.jsonl nat_aligned_edges.jsonl --side aligned > nat_aligned_edges.log 2>&1
  echo "$(date -u +%H:%M:%S) exit $?" >> nat_aligned_edges.log
  /venv/main/bin/python cptn_nat_edges.py --report nat_aligned_edges.jsonl 4 > nat_aligned_edges_report.txt 2>&1
else
  echo "aligned run did not finish, source step not started" > nat_aligned_src.log
fi
rm -f GPU1_HOLD_NAT
echo "$(date -u +%H:%M:%S) SRC_ALL_DONE" >> nat_aligned_src.log
