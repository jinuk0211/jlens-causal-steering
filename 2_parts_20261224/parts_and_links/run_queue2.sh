#!/bin/bash
# GPU 1 order: aligned run of the other session -> SOURCE path without push (refuse, ability) -> edges of the finished cores -> SOURCE path rest -> core rest -> edges rest
# Goes on when GPU1_HOLD_NAT is removed and no cptn_nat*.py of the other session is alive, or when none was alive for 15 minutes in a row.
cd /workspace/cptn_1223
L=queue2.log
say() { echo "$(date -u +%H:%M:%S) $*" >> $L; }
nat() { ps -eo comm,args | awk '$1 ~ /^python/ && /cptn_nat(_src|_edges)?\.py/ {f=1} END {exit !f}'; }
gmem() { nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits; }
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
P=/venv/main/bin/python
say "QUEUE waiting for the other session"
idle=0
while true; do
  if nat; then idle=0; else
    [ -e GPU1_HOLD_NAT ] || break
    idle=$((idle+10)); [ $idle -ge 900 ] && { say "no cptn_nat process for 15 min, going on although GPU1_HOLD_NAT exists"; break; }
  fi
  sleep 10
done
while [ "$(gmem)" -gt 3000 ]; do say "GPU 1 still holds $(gmem) MiB, waiting"; sleep 60; done
src() { say "NATSRC start ($1)"; $P cptn_natsrc.py natsrc.jsonl --kinds $1 >> natsrc.log 2>&1; say "NATSRC exit $? ($1), $(wc -l < natsrc.jsonl) rows"; $P cptn_natsrc_report.py natsrc.jsonl core_cn256_rfork.jsonl > natsrc_report.txt 2>&1; }
edges() { say "EDGES start ($1)"; $P cptn_edges.py UNITS_cn256_rfork.json.gz core_cn256_rfork.jsonl edges_cn256_rfork.jsonl --max-core 200 --bs 2 >> edges.log 2>&1; say "EDGES exit $? ($1), $(wc -l < edges_cn256_rfork.jsonl) rows"; $P cptn_edges_report.py edges_cn256_rfork.jsonl 3 > edges_report.txt 2>&1; }
src refuse,ability
edges first
src defy,refuse_cond
say "CORE start"
$P cptn_core.py UNITS_cn256_rfork.json.gz rows_cn256_rfork.jsonl core_cn256_rfork.jsonl --n 38 --bs 2 >> core_cn256_rfork.log 2>&1
say "CORE exit $?, $(wc -l < core_cn256_rfork.jsonl) rows"
$P cptn_core_report.py core_cn256_rfork.jsonl 45 > core_report.txt 2>&1
edges rest
say "QUEUE_ALL_DONE"
