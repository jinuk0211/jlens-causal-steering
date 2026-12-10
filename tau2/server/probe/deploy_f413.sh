#!/bin/bash
# Pool v4.13 = v4.12 + phase-E FF on GPU 5 may use the 3rd slot when artifacts/ff_phase_e_slots.json says 3 (h-04 11-18 17:2x);
# probe/ff_slots_check.py decides from the measured peaks every f_loop2 pass (called from gpu2_retail_check.py).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cmp -s $P/pool.py $R/tmp_f412/pool.py || { log "pool v4.13: live pool is not v4.12 - nothing deployed"; exit 1; }
mkdir -p $R/tmp_f413 && cp $P/pool.py $R/tmp_f413/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f413.py $R/tmp_f413/pool.py > /dev/null || { log "pool v4.13 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f413/pool.py > $R/probe/logs/pool_f413.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f413.py > $R/probe/logs/test_pool_f413.log 2>&1
grep -q "POOL_F413_TESTS PASS" $R/probe/logs/test_pool_f413.log || { log "pool v4.13 tests FAILED (probe/logs/test_pool_f413.log); nothing deployed"; exit 1; }
cd $R
for i in $(seq 1 60); do pgrep -f "^/home/project-b/LJW/tau2-steer/.venv/bin/python /home/project-b/LJW/tau2-steer/probe/gpu2_retail_check.py" > /dev/null || break; sleep 5; done
cp probe/gpu2_retail_check.py probe/gpu2_retail_check.py.pre_ff && cp probe/gpu2_retail_check.py probe/gpu2_retail_check.py.new
sed -i 's/^    args = ap.parse_args()$/    args = ap.parse_args()\n    __import__("ff_slots_check").run(args.apply)  # h-04 17:2x GPU-5 phase-E FF slot rule, every pass/' probe/gpu2_retail_check.py.new
grep -q 'ff_slots_check' probe/gpu2_retail_check.py.new || { log "gpu2_retail_check hook FAILED; nothing deployed"; exit 1; }
cp probe/ff_slots_check.py.staged probe/ff_slots_check.py && mv probe/gpu2_retail_check.py.new probe/gpu2_retail_check.py
cp $P/pool.py $P/pool.py.pre_f413 && cp $R/tmp_f413/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f413/pool.py || { cp $P/pool.py.pre_f413 $P/pool.py; log "pool v4.13 copy FAILED"; exit 1; }
log "scheduling (h-04 11-18 17:2x, h-c4; no decision change): pool v4.13 = v4.12 + phase-E FF units on GPU 5 may use the third FF slot while artifacts/ff_phase_e_slots.json says 3 (backup pool.py.pre_f413, diff probe/logs/pool_f413.diff, tests probe/logs/test_pool_f413.log PASS); probe/ff_slots_check.py (called every f_loop2 pass from gpu2_retail_check.py, backup .pre_ff) sets 3 when >= 5 retail FF units have peak_gb and 3 x (max FF peak over airline + retail + 0.5) <= 45 GiB, else 2, and logs every change with the peaks. CAST caps, GPU 2, MAX_PROCS unchanged. GPU-5 workers w2-w4 restart on v4.13 between units"
$R/.venv/bin/python probe/ff_slots_check.py --apply
for w in w2 w3 w4; do touch $P/STOP_$w; done
pending="w2 w3 w4"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      (cd $P && PILOT_GPU=5 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.13 (GPU 5)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F413_DONE
