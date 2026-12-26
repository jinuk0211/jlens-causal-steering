#!/bin/bash
cd /workspace/cptn_1223
while kill -0 7045 2>/dev/null; do sleep 30; done
if ! grep -q CPTN_DONE rfork_gpu1.log; then echo "$(date -u +%H:%M:%S) trace ended without CPTN_DONE, flow not started" >> flow_gpu1.log; exit 1; fi
export CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1
/venv/main/bin/python cptn_report.py rows_cn256_rfork.jsonl > trace_report.txt 2>&1
echo "$(date -u +%H:%M:%S) trace done, flow starting on GPU 1" >> flow_gpu1.log
/venv/main/bin/python cptn_flow.py UNITS_cn256_rfork.json.gz flow_cn256_rfork.jsonl --n 39 --device cuda --threads 12 >> flow_gpu1.log 2>&1
/venv/main/bin/python cptn_flow_report.py flow_cn256_rfork.jsonl rows_cn256_rfork.jsonl flow_report.md >> flow_gpu1.log 2>&1
echo "$(date -u +%H:%M:%S) FLOW_ALL_DONE" >> flow_gpu1.log
