#!/bin/bash
# H0 smoke on GPU 2 (A5000, free after the 9B server stopped): one hdetect episode, TRAIN airline task 21, Claude Haiku
# user via the PC proxy, no max_time, live src + tmp_h/poolh, outputs pilot_smoke/.
R=/home/project-b/LJW/tau2-steer
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
busy=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c 4c593ff4)
[ "$busy" = "0" ] || { log "H0 smoke not started: GPU 2 has $busy compute process(es)"; exit 1; }
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || { log "H0 smoke not started: Haiku proxy /health not ok"; exit 1; }
log "H0 smoke started on GPU 2 (A5000): TRAIN airline task 21, hdetect (Claude Haiku user, no max_time, live src, tmp_h/poolh), outputs pilot_smoke/"
cd $R/tau2-bench
nice -n 5 env SMOKE_DOMAIN=airline SMOKE_TASK=21 CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data \
  $R/.venv/bin/python $R/probe/smoke_h.py > $R/probe/logs/smoke_h.log 2>&1
log "H0 smoke done (probe/logs/smoke_h.log): $(grep -h 'finished\|  reward' $R/probe/logs/smoke_h.log | tr '\n' ' ')"
echo SMOKE_H_DONE
