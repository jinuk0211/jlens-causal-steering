#!/bin/bash
# cf_errguard install (CONFIRMATORY, artifacts/cf_errguard_prereg.json): live pool.py <- tmp_cf/poolcf (backup
# pool.py.pre_cf; dry-run tests and smoke must have passed), 48 units appended (pairs adjacent, seeds outer, tasks
# 8,16,32 inner), w1-w4 started on GPU 5, cf pairing loop started.  The backend is unchanged (errguard version).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "cf install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/d7_dose" > /dev/null && fail "a worker / smoke / dose process is running"
[ -f $R/artifacts/cf_errguard_prereg.json ] || fail "no pre-registration"
grep -q "POOL_CF_TESTS PASS" $R/probe/logs/test_pool_cf.log || fail "pool dry-run tests did not pass"
grep -q "SMOKE_CF_DONE" $R/probe/logs/smoke_cf_sh.log || fail "smoke not done"
grep -q "FAIL 0" $R/probe/logs/smoke_cf_sh.log || tail -2 $R/reserve/changes.md | grep -q "cf smoke done.*FAIL 0" || fail "smoke pairing not clean"
cp $P/pool.py $P/pool.py.pre_cf
$R/.venv/bin/python $R/probe/patch_pool_cf.py $P/pool.py || { cp $P/pool.py.pre_cf $P/pool.py; fail "pool patch anchors"; }
cmp -s $P/pool.py $R/tmp_cf/poolcf/pool.py || { cp $P/pool.py.pre_cf $P/pool.py; fail "patched pool differs from the tested tmp_cf/poolcf copy"; }
cp $P/queue.txt $P/queue.pre_cf.txt
{
  cat $P/queue.txt
  echo "# cf_errguard (fork, h-04, CONFIRMATORY held-out): cf_obs / cf_eg pairs adjacent (start together), no max_time; seed = suffix"
  for s in 1 2 3 4 5 6 7 8; do
    for t in 8 16 32; do
      for c in cf_obs cf_eg; do echo "airline $t ${c}_s$s"; done
    done
  done
} > $P/queue.tmp && mv $P/queue.tmp $P/queue.txt
log "cf install: pool.py patched (backup pool.py.pre_cf, identical to the tested copy; existing conditions' argv unchanged); 48 units appended to queue.txt (backup queue.pre_cf.txt): tasks 8,16,32 x seeds 1-8 x cf_obs/cf_eg, pairs adjacent (CONFIRMATORY)"
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "cf install: workers w1-w4 started on GPU 5 (2 pairs at a time, partner barrier)"
(cd $R/tau2-bench && setsid nohup bash $R/probe/cf_pairs_loop.sh >> $R/probe/logs/cf_pairs.log 2>&1 < /dev/null &)
log "cf pairing-invariant loop started (probe/cf_pairs_loop.sh, every 10 min, --no-cutoff; status probe/cf_pairs_status.json)"
echo "$(date +%T) INSTALL_CF_DONE"
