#!/bin/bash
# GPU 1 order from 17:1x UTC: (running) SOURCE path refuse+ability -> swap control of the tool-name cores (other session) -> swap control of the SOURCE cores
# -> edges of the pushed cores -> free generation after a reset -> SOURCE path defy+refuse_cond (+ swap) -> core rest -> edges rest
cd /workspace/cptn_1223
L=queue3.log
say() { echo "$(date -u +%H:%M:%S) $*" >> $L; }
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
P=/venv/main/bin/python
say "QUEUE3 waiting for PID $1 (SOURCE path refuse,ability)"
while kill -0 "$1" 2>/dev/null; do sleep 5; done
say "SOURCE path ended: $(tail -1 natsrc.log | cut -c1-120), $(cat natsrc.jsonl | wc -l) rows"
run() { local n=$1 lg=$2; shift 2; say "$n start"; "$P" "$@" >> $lg 2>&1; say "$n exit $?"; }
srcrep() { $P cptn_natsrc_report.py natsrc.jsonl core_cn256_rfork.jsonl > natsrc_report.txt 2>&1; }
edges() { run "EDGES $1" edges.log cptn_edges.py UNITS_cn256_rfork.json.gz core_cn256_rfork.jsonl edges_cn256_rfork.jsonl --max-core 200 --bs 2; $P cptn_edges_report.py edges_cn256_rfork.jsonl 3 > edges_report.txt 2>&1; }
srcrep
run "NAT_SWAP (other session)" nat_aligned_swap.log cptn_nat_swap.py nat_aligned.jsonl nat_aligned_swap.jsonl
run NATSRC_SWAP natsrc_swap.log cptn_natsrc_swap.py natsrc.jsonl natsrc_swap.jsonl
edges first
run NATGEN natgen.log cptn_natgen.py natsrc.jsonl natgen.jsonl --per 6
run "NATSRC defy,refuse_cond" natsrc.log cptn_natsrc.py natsrc.jsonl --kinds defy,refuse_cond
srcrep
run "NATSRC_SWAP rest" natsrc_swap.log cptn_natsrc_swap.py natsrc.jsonl natsrc_swap.jsonl
run CORE core_cn256_rfork.log cptn_core.py UNITS_cn256_rfork.json.gz rows_cn256_rfork.jsonl core_cn256_rfork.jsonl --n 38 --bs 2
$P cptn_core_report.py core_cn256_rfork.jsonl 45 > core_report.txt 2>&1
edges rest
say "QUEUE_ALL_DONE"
