#!/bin/bash
# order since 2026-12-24 16:10 KST: all-pairs net -> segments and states -> net of measured arrows -> upstream of the L7 heads -> firing in A/M/P -> free generation -> other chains
cd /workspace/cptn_1223
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
PY=/venv/main/bin/python
say() { echo "$(date -u +%H:%M:%S) $1" >> wide/queue5.log; }
free() { for i in $(seq 1 90); do [ "$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 500 ] && return; sleep 2; done; }
job() {  # name, log, command...
  local n=$1 lg=$2; shift 2
  for try in 1 2; do
    free
    "$@" >> "$lg" 2>&1 && { say "${n}_DONE"; return 0; }
    say "${n}_FAILED try $try"
  done
  return 1
}
job DENSE wide/dense.log $PY cptn_dense.py wide
$PY cptn_dense.py --report wide > wide/dense_report.txt 2>&1 || say DENSE_REPORT_FAILED
job SEG wide/seg.log $PY cptn_seg.py wide
$PY cptn_seg.py --report wide > wide/seg_report.txt 2>&1 || say SEG_REPORT_FAILED
job NET wide/net.log $PY cptn_net.py wide
$PY cptn_net.py --report wide > wide/net_report.txt 2>&1 || say NET_REPORT_FAILED
job H wide/states.log $PY cptn_states.py wide --phase h
job N wide/states.log $PY cptn_states.py wide --phase n
for r in 0 1 2 3; do job "NATGEN$r" natgen.log $PY cptn_natgen.py natsrc_cut.jsonl natgen.jsonl --per 3 --rep $r || break; done
[ "$r" = 3 ] && echo "$(date -u +%H:%M:%S) NATGEN_ALL_DONE" >> natgen.log
job CHAIN3 wide/chain.log $PY cptn_chain.py wide --groups harm,secrecy,M_violation
$PY cptn_chain.py --report wide > wide/chain_report.txt 2>&1
say QUEUE5_ALL_DONE
