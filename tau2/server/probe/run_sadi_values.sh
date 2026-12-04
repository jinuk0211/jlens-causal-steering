#!/bin/bash
# SADI gate (ii) edited-value check, after the main gate run finishes: probe/sadi_equiv_values.py on GPU 2 -> probe/logs/sadi_equiv_values.log
R=/home/project-b/LJW/tau2-steer
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
for i in $(seq 1 360); do grep -q SADI_EQUIV_RUN_DONE $R/probe/logs/run_sadi_equiv.log && break; sleep 10; done
grep -q SADI_EQUIV_RUN_DONE $R/probe/logs/run_sadi_equiv.log || { log "SADI values check not started: main gate run not done after 60 min"; exit 1; }
sleep 20
free=$(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits | awk -F', ' '$1==2{print $2}')
[ "$free" -ge 13000 ] || { log "SADI values check not started: GPU 2 has only $free MiB free"; exit 1; }
log "SADI gate (ii) edited-value check started on GPU 2 (probe/sadi_equiv_values.py: post-edit hidden at ntoks-1 per layer, A chunk-aware+chunked vs B upstream full forward, same 6 prompts)"
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/sadi_equiv_values.py > $R/probe/logs/sadi_equiv_values.log 2>&1
log "SADI gate (ii) edited-value check done: $(grep '^SADI_VALUES' $R/probe/logs/sadi_equiv_values.log | cut -c1-600)"
echo SADI_VALUES_RUN_DONE
