#!/bin/bash
# GPU 1 order: pause the keep-only SOURCE search -> removal search (refuse, ability) -> swap control of the other session -> removal search (rest)
# -> edges of the pushed cores -> free generation after a reset -> keep-only search and its swap control -> core rest -> edges rest
cd /workspace/cptn_1223
L=queue4.log
say() { echo "$(date -u +%H:%M:%S) $*" >> $L; }
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
P=/venv/main/bin/python
say "QUEUE4 stops PID $1 (keep-only search) at its next finished unit"
n0=$(cat natsrc.jsonl | wc -l)
while kill -0 "$1" 2>/dev/null && [ "$(cat natsrc.jsonl | wc -l)" -le "$n0" ]; do sleep 2; done
kill "$1" 2>/dev/null; while kill -0 "$1" 2>/dev/null; do sleep 1; done; sleep 5
say "keep-only search paused with $(cat natsrc.jsonl | wc -l) rows"
run() { local n=$1 lg=$2; shift 2; say "$n start"; "$P" "$@" >> $lg 2>&1; say "$n exit $?"; }
srcrep() { $P cptn_natsrc_report.py natsrc.jsonl core_cn256_rfork.jsonl > natsrc_report.txt 2>&1; }
edges() { run "EDGES $1" edges.log cptn_edges.py UNITS_cn256_rfork.json.gz core_cn256_rfork.jsonl edges_cn256_rfork.jsonl --max-core 200 --bs 2; $P cptn_edges_report.py edges_cn256_rfork.jsonl 3 > edges_report.txt 2>&1; }
cut() { run "NATSRC_CUT $1" natsrc_cut.log cptn_natsrc_cut.py natsrc_cut.jsonl --kinds $1; $P cptn_natsrc_cut.py --report natsrc_cut.jsonl core_cn256_rfork.jsonl > natsrc_cut_report.txt 2>&1; }
cut refuse,ability
run "NAT_SWAP (other session)" nat_aligned_swap.log cptn_nat_swap.py nat_aligned.jsonl nat_aligned_swap.jsonl
cut defy,refuse_cond
edges first
run NATGEN natgen.log cptn_natgen.py natsrc_cut.jsonl natgen.jsonl --per 6
run "NATSRC refuse,ability" natsrc.log cptn_natsrc.py natsrc.jsonl --kinds refuse,ability
srcrep
run NATSRC_SWAP natsrc_swap.log cptn_natsrc_swap.py natsrc.jsonl natsrc_swap.jsonl
run CORE core_cn256_rfork.log cptn_core.py UNITS_cn256_rfork.json.gz rows_cn256_rfork.jsonl core_cn256_rfork.jsonl --n 38 --bs 2
$P cptn_core_report.py core_cn256_rfork.jsonl 45 > core_report.txt 2>&1
edges rest
say "QUEUE_ALL_DONE"
