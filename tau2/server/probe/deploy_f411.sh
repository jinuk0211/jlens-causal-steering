#!/bin/bash
# Pool v4.11 = v4.10 + GPU-2 phase-E order by projected makespan + phase-E arm order (h-04 11-18 10:3x/10:4x, scheduling only),
# and f_select's R4 no-arm wording.  Tests first; then live files, the deploy_f410 loop stopped, w2-w6 restarted between units.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cmp -s $P/pool.py $R/tmp_f410/pool.py || { log "pool v4.11: live pool is not v4.10 - nothing deployed"; exit 1; }
mkdir -p $R/tmp_f411 $R/tmp_pm3 && cp $P/pool.py $R/tmp_f411/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f411.py $R/tmp_f411/pool.py > /dev/null || { log "pool v4.11 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f411/pool.py > $R/probe/logs/pool_f411.diff
for f in f_select.py f_dose.py build_f_queue.py; do cp $R/probe/$f $R/tmp_pm3/$f; done
$R/.venv/bin/python $R/probe/patch_fsel_fallback.py $R/tmp_pm3/f_select.py > /dev/null || { log "f_select fallback patch FAILED; nothing deployed"; exit 1; }
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f411.py > $R/probe/logs/test_pool_f411.log 2>&1
grep -q "POOL_F411_TESTS PASS" $R/probe/logs/test_pool_f411.log || { log "pool v4.11 tests FAILED (probe/logs/test_pool_f411.log); nothing deployed"; exit 1; }
for t in test_fsel_pm test_fdose_prune; do
  FSEL=$R/tmp_pm3/f_select.py FDOSE=$R/tmp_pm3/f_dose.py CUDA_VISIBLE_DEVICES= $R/.venv/bin/python -u $R/probe/$t.py > $R/probe/logs/${t}_fallback.log 2>&1
done
grep -q "FSEL_PM_TESTS PASS" $R/probe/logs/test_fsel_pm_fallback.log && grep -q "FDOSE_PRUNE_TESTS PASS" $R/probe/logs/test_fdose_prune_fallback.log \
  || { log "f_select fallback tests FAILED (probe/logs/test_*_fallback.log); nothing deployed"; exit 1; }
for p in $(pgrep -u $(id -u) -f "^bash probe/deploy_f410.sh"); do ps -o args= --ppid $p | grep -q pool.py || kill $p; done
for i in $(seq 1 60); do pgrep -f "^/home/project-b/LJW/tau2-steer/.venv/bin/python /home/project-b/LJW/tau2-steer/probe/f_select.py" > /dev/null || break; sleep 5; done
cp $R/probe/f_select.py $R/probe/f_select.py.pre_fallback && cp $R/tmp_pm3/f_select.py $R/probe/f_select.py.new && mv $R/probe/f_select.py.new $R/probe/f_select.py
cp $P/pool.py $P/pool.py.pre_f411 && cp $R/tmp_f411/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f411/pool.py || { cp $P/pool.py.pre_f411 $P/pool.py; log "pool v4.11 copy FAILED"; exit 1; }
mk=$(grep -o "info makespan: .*" $R/probe/logs/test_pool_f411.log | cut -c1-80)
log "scheduling (h-04 11-18 10:3x + 10:4x, no decision change): pool v4.11 = v4.10 + (a) GPU-2 phase-E order by projected makespan: at every claim, remaining FF / non-FF worker-h (per-condition mean minutes, ready + claimed units) decide between keep = max(FF/2, non-FF/3) and switch = max(FF/3, non-FF/1); GPU 2 prefers phase-E FF (exclusive) only when switch < keep, and then leaves phase-E non-FF out so the exclusive FF can start (a plain 'FF finishes later' ratio would flip GPU 2 to FF while the non-FF backlog still exceeds one spare GPU-5 process and lengthen the makespan); (b) phase-E arm order (makespan stays primary): non-FF arms f_detect, caa, austeer, mera; FF arms sadi, iti, then CAST last (phase-E only; phase S keeps CAST-first); retail / airline stay interleaved inside an arm. Phase-S priority, MAX_PROCS, the (relaxed) CAST caps and pinning unchanged. Backup pool.py.pre_f411, diff probe/logs/pool_f411.diff, tests probe/logs/test_pool_f411.log PASS ($mk). probe/f_select.py (backup .pre_fallback; tests PASS): a method whose every run rung is ineligible gets fallback '<M>: no non-degenerate strength on this agent (<rungs> all ≥ 50% degenerate[; <rungs> not run])' and no phase-E arm (R4; for CAST if s1, s0.5 and s0.25 all end >= 12/24 degenerate). w2-w6 restart on v4.11 between units"
for w in w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.11 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F411_DONE
