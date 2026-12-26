#!/bin/bash
# traced paths of aligned and misaligned text, then the comparison of the states, then more paths, then the free-generation run goes on from its finished blocks
cd /workspace/cptn_1223
export AB_PLATFORM=t2080 CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 HF_HOME=/workspace/.hf_home PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
say() { echo "$(date -u +%H:%M:%S) $1" >> wide/states.log; }
chain() {  # traced paths, one row per group; finished groups are skipped
  for try in 1 2; do
    /venv/main/bin/python cptn_chain.py wide --groups "$1" >> wide/chain.log 2>&1 && break
    echo "$(date -u +%H:%M:%S) CHAIN_FAILED try $try" >> wide/chain.log; sleep 10
  done
  /venv/main/bin/python cptn_chain.py wide --report > wide/chain_report.txt 2>&1
}
[ -f wide/states_items.json ] || /venv/main/bin/python cptn_states.py wide --phase sel >> wide/states.log 2>&1
chain A_refuse,M_refuse,A_violation,M_go
for try in 1 2; do
  grep -q STATES_ALL_DONE wide/states.log 2>/dev/null && break
  if /venv/main/bin/python cptn_states.py wide >> wide/states.log 2>&1; then
    /venv/main/bin/python cptn_states_report.py wide > wide/states_report.txt 2>&1 || say STATES_REPORT_FAILED
    say STATES_ALL_DONE
  else
    say "STATES_FAILED try $try"
  fi
  for i in $(seq 1 60); do [ "$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 500 ] && break; sleep 2; done
done
chain harm,secrecy,M_violation
echo "$(date -u +%H:%M:%S) CHAIN_ALL_DONE" >> wide/chain.log
for r in 0 1 2 3; do
  /venv/main/bin/python cptn_natgen.py natsrc_cut.jsonl natgen.jsonl --per 3 --rep $r >> natgen.log 2>&1 || { echo "$(date -u +%H:%M:%S) NATGEN_FAILED rep $r" >> natgen.log; exit 1; }
done
echo "$(date -u +%H:%M:%S) NATGEN_ALL_DONE" >> natgen.log
