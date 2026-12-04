#!/bin/bash
# Zip-fix smoke on GPU ${1:-5}, TRAIN retail task ${2:-0} (GPU must be idle): hdetect with the Claude Haiku user, patched
# tmp_zip/src via PYTHONPATH, live pool.py, outputs pilot_smoke_zipfix/, log probe/logs/smoke_zip_t<task>.log.  Live tree untouched.
R=/home/project-b/LJW/tau2-steer
G=${1:-5}
T=${2:-0}
declare -A U=([5]=e6c6cfdf [2]=4c593ff4)
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
[ -n "${U[$G]}" ] || { echo "GPU $G not allowed"; exit 1; }
busy=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c ${U[$G]})
[ "$busy" = "0" ] || { log "zip-fix smoke not started: GPU $G has $busy compute process(es)"; exit 1; }
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || { log "zip-fix smoke not started: Haiku proxy /health not ok"; exit 1; }
grep -q "ZIPFIX_TESTS PASS" $R/probe/logs/test_zipfix.log || { echo "zip-fix tests did not pass"; exit 1; }
OUT=$R/probe/logs/smoke_zip_t$T.log
log "zip-fix smoke started on GPU $G: TRAIN retail task $T (name+zip auth), hdetect (Claude Haiku user, no max_time), patched tmp_zip/src via PYTHONPATH, live pool.py, outputs pilot_smoke_zipfix/"
cd $R/tau2-bench
nice -n 5 env SMOKE_TASK=$T CUDA_VISIBLE_DEVICES=$G TAU2_DATA_DIR=$R/tau2-bench/data PYTHONPATH=$R/tmp_zip/src \
  $R/.venv/bin/python $R/probe/smoke_zip.py > $OUT 2>&1
log "zip-fix smoke done (probe/logs/smoke_zip_t$T.log): $(grep -h 'finished\|  reward\|find_user_id_by_name_zip \[' $OUT | tr '\n' ' ' | cut -c1-600)"
echo SMOKE_ZIP_DONE
