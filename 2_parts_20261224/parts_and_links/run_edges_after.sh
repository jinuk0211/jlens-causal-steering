#!/bin/bash
# waits for the core search (PID in $1), then measures the edges of the cores on GPU 1
cd /workspace/cptn_1223
while kill -0 "$1" 2>/dev/null; do sleep 10; done
if ! grep -q CORE_DONE core_cn256_rfork.log; then echo "$(date -u +%H:%M:%S) core search ended without CORE_DONE, edges not started" >> edges.log; exit 1; fi
/venv/main/bin/python cptn_core_report.py core_cn256_rfork.jsonl 45 > core_report.txt 2>&1
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1
/venv/main/bin/python cptn_edges.py UNITS_cn256_rfork.json.gz core_cn256_rfork.jsonl edges_cn256_rfork.jsonl --max-core 200 --bs 2 >> edges.log 2>&1
/venv/main/bin/python cptn_edges_report.py edges_cn256_rfork.jsonl 3 > edges_report.txt 2>&1
echo "$(date -u +%H:%M:%S) EDGES_ALL_DONE" >> edges.log
