#!/bin/bash
# Pool v4.2 (full-forward exclusivity on GPU 2, h-04 rule (b)) + w6 on GPU 2.  Tests first (tmp_f42), then the live pool
# (backup pool.py.pre_f42), w5 restarted between units on v4.2, then w6 started on GPU 2.  GPU-5 workers keep v4.1 (the
# rule only acts on GPU 2).  Never touches a running unit.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f42 && cp $P/pool.py $R/tmp_f42/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f42.py $R/tmp_f42/pool.py > /dev/null || { log "pool v4.2 patch FAILED (anchor)"; exit 1; }
diff -u $P/pool.py $R/tmp_f42/pool.py > $R/probe/logs/pool_f42.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f42.py > $R/probe/logs/test_pool_f42.log 2>&1
grep -q "POOL_F42_TESTS PASS" $R/probe/logs/test_pool_f42.log || { log "pool v4.2 tests FAILED (probe/logs/test_pool_f42.log); w6 not started"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f42 && cp $R/tmp_f42/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f42/pool.py || { cp $P/pool.py.pre_f42 $P/pool.py; log "pool v4.2 copy FAILED"; exit 1; }
log "pool v4.2 deployed (backup pool.py.pre_f42, diff probe/logs/pool_f42.diff, tests probe/logs/test_pool_f42.log PASS incl. a 3-worker sim with 2 GPU-2 workers: no FF unit overlapped another GPU-2 unit): on GPU 2 a full-forward unit (sadi/cast/iti) runs alone and nothing starts while one runs (markers claims/ffx_gpu2 under a mutex). Restarting w5 between units, then starting w6 on GPU 2"
touch $P/STOP_w5
while worker_pid w5 > /dev/null; do sleep 5; done
rm -f $P/STOP_w5
(cd $P && PILOT_GPU=2 nohup bash worker.sh w5 >> logs/w5.log 2>&1 < /dev/null &)
sleep 20
(cd $P && PILOT_GPU=2 nohup bash worker.sh w6 >> logs/w6.log 2>&1 < /dev/null &)
sleep 20
log "w5 restarted on pool v4.2 and w6 started on GPU 2 (both v4.2; GPU-5 workers stay on v4.1, unaffected by the GPU-2 rule)"
echo DEPLOY_F42_DONE
