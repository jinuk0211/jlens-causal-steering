#!/bin/bash
# errguard smoke on GPU 5 (free, no workers): task 21 errguard_s1 with the tmp_eg tree, outputs pilot_smoke/,
# then the pairing check of that smoke episode against d7obs_s1 (task 21).
R=/home/project-b/LJW/tau2-steer
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null && { log "errguard smoke not started: a worker is running"; exit 1; }
log "errguard smoke started on GPU 5: task ${SMOKE_TASK:-21} ${SMOKE_CONDS:-errguard_s1}, tmp_eg tree via PYTHONPATH, outputs pilot_smoke/ (log probe/logs/smoke_eg.log)"
cd $R/tau2-bench
nice -n 5 env CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data PYTHONPATH=$R/tmp_eg/src \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $R/.venv/bin/python $R/probe/smoke_eg.py > $R/probe/logs/smoke_eg.log 2>&1
rc=$?
pc=$(CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/d7s_pairs.py --b errguard --b-prefix pilot_smoke --tasks ${SMOKE_TASK:-21} --seeds 1 --out eg_smoke_pairs 2>&1 | tail -1)
log "errguard smoke: exit $rc (probe/logs/smoke_eg.log); pairing vs d7obs_s1: $pc"
echo SMOKE_SH_DONE
