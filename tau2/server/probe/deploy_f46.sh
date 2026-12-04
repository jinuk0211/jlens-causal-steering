#!/bin/bash
# Pool v4.6 (CAST first inside the FF claim group; scheduling only) - tests in tmp_f46, live pool (backup pool.py.pre_f46),
# then every worker restarted on v4.6 as soon as it finishes its current unit (never mid-unit).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f46 && cp $P/pool.py $R/tmp_f46/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f46.py $R/tmp_f46/pool.py > /dev/null || { log "pool v4.6 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f46/pool.py > $R/probe/logs/pool_f46.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f46.py > $R/probe/logs/test_pool_f46.log 2>&1
grep -q "POOL_F46_TESTS PASS" $R/probe/logs/test_pool_f46.log || { log "pool v4.6 tests FAILED (probe/logs/test_pool_f46.log); nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f46 && cp $R/tmp_f46/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f46/pool.py || { cp $P/pool.py.pre_f46 $P/pool.py; log "pool v4.6 copy FAILED"; exit 1; }
early=$(grep -o "sim v4.6: [0-9]*/6 CAST units started before the last sadi/iti start" $R/probe/logs/test_pool_f46.log | grep -o "[0-9]*/6")
early_o=$(grep -o "info sim live v4.5: [0-9]*/6" $R/probe/logs/test_pool_f46.log | grep -o "[0-9]*/6")
log "scheduling fix (h-04 11-18 04:1x, no decision change): pool v4.6 deployed (backup pool.py.pre_f46, diff probe/logs/pool_f46.diff, tests probe/logs/test_pool_f46.log PASS; sim shaped like the live queue: $early CAST units started before the last sadi/iti start vs $early_o on v4.5): f_cast units lead the full-forward claim group on both GPUs (GPU 5 = cast FF, other FF, non-FF; GPU 2 = non-FF, cast FF, other FF), so a worker taking an FF unit takes cast_s0.5 (later cast_s0.25 if R3 triggers) whenever the 1-CAST-per-GPU cap is free and sadi/iti otherwise; the cast_s0.5 R3 verdict comes early instead of serially at the queue tail. All 6 workers restart on v4.6 as each finishes its current unit; running units untouched"
for w in w1 w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w1 w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.6 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F46_DONE
