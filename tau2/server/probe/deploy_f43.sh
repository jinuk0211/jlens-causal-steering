#!/bin/bash
# Pool v4.3 (one f_cast unit per GPU; scheduling only) - tests in tmp_f43, live pool (backup pool.py.pre_f43), then each GPU-5
# worker (w1-w4) restarted on v4.3 as soon as it finishes its current unit (never mid-unit).  GPU-2 workers keep v4.2: the
# GPU-2 full-forward exclusivity already allows only one FF (so one CAST) unit there.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f43 && cp $P/pool.py $R/tmp_f43/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f43.py $R/tmp_f43/pool.py > /dev/null || { log "pool v4.3 patch FAILED (anchor)"; exit 1; }
diff -u $P/pool.py $R/tmp_f43/pool.py > $R/probe/logs/pool_f43.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f43.py > $R/probe/logs/test_pool_f43.log 2>&1
grep -q "POOL_F43_TESTS PASS" $R/probe/logs/test_pool_f43.log || { log "pool v4.3 tests FAILED (probe/logs/test_pool_f43.log); nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f43 && cp $R/tmp_f43/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f43/pool.py || { cp $P/pool.py.pre_f43 $P/pool.py; log "pool v4.3 copy FAILED"; exit 1; }
log "scheduling fix (h-04, no decision change): pool v4.3 deployed (backup pool.py.pre_f43, diff probe/logs/pool_f43.diff, tests probe/logs/test_pool_f43.log PASS): at most one f_cast unit per GPU (claims/cap_cast_gpu<g>, taken before the full-forward slot, released with it), so the second GPU-5 FF slot stays available to sadi/iti; a refused claim moves on to the next eligible unit. GPU-5 workers w1-w4 restart on v4.3 as each finishes its current unit (the two running CAST units are untouched); GPU-2 workers stay on v4.2 (their FF exclusivity already allows one CAST)"
for w in w1 w2 w3 w4; do touch $P/STOP_$w; done
pending="w1 w2 w3 w4"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w; (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.3"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F43_DONE
