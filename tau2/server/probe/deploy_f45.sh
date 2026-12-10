#!/bin/bash
# Pool v4.5 (h-04 AMENDMENT affinity scope) + f_monitor (GPUMIX on pinned only, FF-bound ETA) - tests in tmp_f45, live pool
# (backup pool.py.pre_f45), then every worker restarted on v4.5 as soon as it finishes its current unit (never mid-unit).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f45 && cp $P/pool.py $R/tmp_f45/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f45.py $R/tmp_f45/pool.py > /dev/null || { log "pool v4.5 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f45/pool.py > $R/probe/logs/pool_f45.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f45.py > $R/probe/logs/test_pool_f45.log 2>&1
grep -q "POOL_F45_TESTS PASS" $R/probe/logs/test_pool_f45.log || { log "pool v4.5 tests FAILED (probe/logs/test_pool_f45.log); nothing deployed"; exit 1; }
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/f_monitor_new.py --out f_monitor_test > $R/probe/logs/f_monitor_new.log 2>&1 \
  && grep -q "^f done" $R/probe/logs/f_monitor_new.log || { log "f_monitor update FAILED (probe/logs/f_monitor_new.log); nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f45 && cp $R/tmp_f45/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f45/pool.py || { cp $P/pool.py.pre_f45 $P/pool.py; log "pool v4.5 copy FAILED"; exit 1; }
cp $R/probe/f_monitor.py $R/probe/f_monitor.py.pre_f45 && mv $R/probe/f_monitor_new.py $R/probe/f_monitor.py
log "AMENDMENT affinity scope: always-on baselines unpinned (no shared prefix with f_detect); f_detect/J5 stay pinned (h-04 11-18 ~01:5x, labelled amendment). Pool v4.5 (backup pool.py.pre_f45, diff probe/logs/pool_f45.diff, tests probe/logs/test_pool_f45.log PASS incl. sim A: GPU 5 drained GPU-2-owned FF units, f_detect only on its owner GPU, <= 2 FF / <= 1 CAST per GPU, no GPU-2 FF overlap; sim B: new tasks owned evenly): (1) per-task GPU affinity only for pinned conditions (f_detect, h3_*, any non-baseline F condition such as J5); f_caa/f_cast/f_mera/f_sadi/f_iti/f_austeer incl. extensions run on either GPU and take no ownership; GPU UUID per unit still recorded in pilot/h3_runs; (2) GPU 5 claims full-forward units (sadi/cast/iti, any task) first within its 2 FF slots + 1-CAST cap, then non-FF; GPU 2 keeps non-FF first (FF runs exclusively there only when no non-FF unit is claimable); (3) new task ownership (f_detect/J5) goes to the least-owned GPU (phase E balance); (4) the FF slot check now precedes the ownership take (a refused claim no longer takes a task). probe/f_monitor.py (backup .pre_f45): GPUMIX only for pinned conditions, baseline units per GPU, ETA = max(worker-h / 6, full-forward h / 3 slots), .skip units not pending. All 6 workers restart on v4.5 as each finishes its current unit; running units untouched"
for w in w1 w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w1 w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.5 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F45_DONE
