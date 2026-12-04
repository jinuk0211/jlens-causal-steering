#!/bin/bash
# h-04 11-18 08:5x "per-method selection and phase-E append (scheduling)": pool v4.8 (phase S before phase E) + f_select.py
# --per-method + build_f_queue.phase_e_block + gpu2_retail_check.py + f_loop2.sh.  Tests first (tmp_f48 pool, staged tmp_pm
# f_select/build_f_queue against a synthetic setup); then the live files (backups *.pre_f48 / *.pre_pm), the old f_loop.sh
# (pid 1503637) stopped while it sleeps and f_loop2.sh started, then w2-w6 restarted on v4.8 as each finishes its unit.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f48 && cp $P/pool.py $R/tmp_f48/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f48.py $R/tmp_f48/pool.py > /dev/null || { log "pool v4.8 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f48/pool.py > $R/probe/logs/pool_f48.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f48.py > $R/probe/logs/test_pool_f48.log 2>&1
grep -q "POOL_F48_TESTS PASS" $R/probe/logs/test_pool_f48.log || { log "pool v4.8 tests FAILED (probe/logs/test_pool_f48.log); nothing deployed"; exit 1; }
FSEL=$R/tmp_pm/f_select.py CUDA_VISIBLE_DEVICES= $R/.venv/bin/python -u $R/probe/test_fsel_pm.py > $R/probe/logs/test_fsel_pm.log 2>&1
grep -q "FSEL_PM_TESTS PASS" $R/probe/logs/test_fsel_pm.log || { log "per-method selection tests FAILED (probe/logs/test_fsel_pm.log); nothing deployed"; exit 1; }
dry=$(CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/tmp_pm/f_select.py --per-method 2>&1 | tail -1)
echo "$dry" | grep -q "^f_select per-method report" || { log "per-method dry run FAILED: $dry; nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f48 && cp $R/tmp_f48/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f48/pool.py || { cp $P/pool.py.pre_f48 $P/pool.py; log "pool v4.8 copy FAILED"; exit 1; }
for f in f_select.py build_f_queue.py; do cp $R/probe/$f $R/probe/$f.pre_pm && cp $R/tmp_pm/$f $R/probe/$f; done
for f in gpu2_retail_check.py f_loop2.sh; do cp $R/tmp_pm/$f $R/probe/$f; done
log "per-method selection and phase-E append (scheduling) (h-04 11-18 08:5x, no decision change): (1) probe/f_select.py --per-method (backup .pre_pm; tests probe/logs/test_fsel_pm.log PASS): a method is selected by the pre-registered rule on its own TRAIN rungs as soon as every queued TRAIN unit of it is finished or skipped, none is failed (a failed unit waits for its ops-rule retry and is logged), f_dose owes it no further R3 extension, and f_detect TRAIN is complete (MERA fallback vs f_detect); artifacts/f_selection/<m>.json; (2) phase E appended at once: f_detect x 76 (airline held-out 26 + retail 50, hdetect order, pinned, new tasks to the least-owned GPU) at the first selection, then each chosen strength x 76 when its method is selected (no arm for a fallback); CAST gets its arm after s0.5 and s0.25 resolve; combined artifacts/f_selection.json once all six are selected; (3) pool v4.8 (backup pool.py.pre_f48, tests probe/logs/test_pool_f48.log PASS): phase S units are claimed before phase E units on every GPU, FF-first / CAST-first / non-FF-first orders kept inside each phase, MAX_PROCS and R-rules unchanged; (4) probe/gpu2_retail_check.py: after the first 3 retail units on GPU 2, margin = 23.40 - (peak + 0.5) - (resident + 0.5) GiB; < 2 GiB -> STOP_w6 (GPU 2 one process for retail); (5) probe/f_loop2.sh replaces f_loop.sh (monitor, f_dose, per-method selection, retail check every 10 min). Dry run now: $dry"
for i in $(seq 1 120); do
  kids=$(ps -o args= --ppid 1503637 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')
  [ "$kids" = "sleep " ] && break
  sleep 5
done
if [ "$kids" = "sleep " ]; then
  kill 1503637 && log "old probe/f_loop.sh (pid 1503637) stopped while sleeping; probe/f_loop2.sh started"
else
  log "old probe/f_loop.sh did not reach its sleep within 10 min (children: $kids); f_loop2 NOT started"; exit 1
fi
(setsid nohup bash $R/probe/f_loop2.sh > $R/probe/logs/f_loop2.log 2>&1 < /dev/null &)
for w in w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.8 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F48_DONE
