#!/bin/bash
# cf smoke on GPU 5 (free): cf_obs_s1 and cf_eg_s1 on TRAIN task 21 started together as two processes (no max_time),
# outputs pilot_smoke/; then the pairing check of the two with --no-cutoff.
R=/home/project-b/LJW/tau2-steer
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null && { log "cf smoke not started: a worker is running"; exit 1; }
log "cf smoke started on GPU 5: TRAIN task 21, cf_obs_s1 + cf_eg_s1 concurrently (live src, tmp_cf/poolcf, no max_time), outputs pilot_smoke/"
cd $R/tau2-bench
for c in cf_obs_s1 cf_eg_s1; do
  nice -n 5 env SMOKE_TASK=21 SMOKE_CONDS=$c CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data \
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $R/.venv/bin/python $R/probe/smoke_cf.py > $R/probe/logs/smoke_cf_$c.log 2>&1 &
done
wait
pc=$(CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/d7s_pairs.py --a cf_obs --a-prefix pilot_smoke --b cf_eg --b-prefix pilot_smoke \
     --tasks 21 --seeds 1 --no-cutoff --out cf_smoke_pairs 2>&1 | tail -1)
log "cf smoke done (probe/logs/smoke_cf_cf_{obs,eg}_s1.log): $(grep -h 'finished' $R/probe/logs/smoke_cf_cf_*_s1.log | tr '\n' ' '); pairing: $pc"
echo SMOKE_CF_DONE
