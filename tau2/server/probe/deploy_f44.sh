#!/bin/bash
# Pool v4.4 (GPU-2 workers claim non-FF first; scheduling only) - tests in tmp_f44, live pool (backup pool.py.pre_f44), then
# each GPU-2 worker (w5, w6) restarted on v4.4 as soon as it finishes its current unit (never mid-unit).  GPU-5 workers keep
# v4.3: ff_last() changes nothing on GPU 5.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f44 && cp $P/pool.py $R/tmp_f44/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f44.py $R/tmp_f44/pool.py > /dev/null || { log "pool v4.4 patch FAILED (anchor)"; exit 1; }
diff -u $P/pool.py $R/tmp_f44/pool.py > $R/probe/logs/pool_f44.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f44.py > $R/probe/logs/test_pool_f44.log 2>&1
grep -q "POOL_F44_TESTS PASS" $R/probe/logs/test_pool_f44.log || { log "pool v4.4 tests FAILED (probe/logs/test_pool_f44.log); nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f44 && cp $R/tmp_f44/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f44/pool.py || { cp $P/pool.py.pre_f44 $P/pool.py; log "pool v4.4 copy FAILED"; exit 1; }
log "scheduling fix (h-04 01:29, no decision change): pool v4.4 deployed (backup pool.py.pre_f44, diff probe/logs/pool_f44.diff, tests probe/logs/test_pool_f44.log PASS incl. a 3-worker sim: on GPU 2 no FF unit started before the last non-FF start): GPU-2 workers claim every claimable non-FF unit before any FF unit (sadi/cast/iti), so an FF unit starts on GPU 2 only when no non-FF GPU-2 unit is claimable; strict per-task GPU affinity unchanged (GPU-2-owned CAST units stay on GPU 2). w5/w6 restart on v4.4 as each finishes its current unit (the running GPU-2 CAST unit is untouched); GPU-5 workers stay on v4.3 (the rule is a no-op there)"
for w in w5 w6; do touch $P/STOP_$w; done
pending="w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w; (cd $P && PILOT_GPU=2 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.4"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F44_DONE
