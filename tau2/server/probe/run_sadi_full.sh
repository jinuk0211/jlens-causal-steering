#!/bin/bash
# Option F exactness test (probe/sadi_full_equiv.py) on GPU 2 with the tmp_sadifull backend -> probe/logs/sadi_full_equiv.log
R=/home/project-b/LJW/tau2-steer
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
free=$(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits | awk -F', ' '$1==2{print $2}')
[ "$free" -ge 14000 ] || { log "SADI option F test not started: GPU 2 has only $free MiB free"; exit 1; }
log "SADI option F test started on GPU 2 (probe/sadi_full_equiv.py, tmp_sadifull backend: official SADI active turn -> one full-prompt forward, upstream sadi.py unchanged; diff probe/logs/sadifull.diff, pytest 36 passed): F (production chunk 4096) vs upstream B (chunk 0), 6 prompts + the longest logged trigger prompt"
cd $R/tau2-bench
PYTHONPATH=$R/tmp_sadifull/src CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/sadi_full_equiv.py > $R/probe/logs/sadi_full_equiv.log 2>&1
log "SADI option F test done: $(grep '^SADI_FULL' $R/probe/logs/sadi_full_equiv.log | cut -c1-600)"
echo SADI_FULL_RUN_DONE
