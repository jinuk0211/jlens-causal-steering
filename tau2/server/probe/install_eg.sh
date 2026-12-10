#!/bin/bash
# errguard install (EXPLORATORY, artifacts/errguard_prereg.json): live jlens_backend.py + test <- tmp_eg (backup
# probe/*.pre_eg; tmp_eg src must differ from live only in jlens_backend.py, tmp_eg tests passed, smoke done),
# pool.py patched (backup pool.py.pre_eg), 24 units appended, w1-w4 started on GPU 5, pairing loop started.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
T=$R/tau2-bench
E=$R/tmp_eg
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "errguard install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/d7_dose" > /dev/null && fail "a worker / smoke / dose process is running"
[ -f $R/artifacts/errguard_prereg.json ] || fail "no pre-registration"
grep -q " passed" $R/probe/logs/tmp_eg_tests.log && ! grep -q "failed\|error" $R/probe/logs/tmp_eg_tests.log || fail "tmp_eg tests did not pass"
grep -q SMOKE_DONE $R/probe/logs/smoke_eg.log || fail "smoke not done"
d=$(diff -rq -x __pycache__ $T/src $E/src)
[ "$d" = "Files $T/src/tau2/agent/jlens_backend.py and $E/src/tau2/agent/jlens_backend.py differ" ] || fail "src trees differ beyond jlens_backend.py: $d"

cp $T/src/tau2/agent/jlens_backend.py $R/probe/jlens_backend.py.pre_eg
cp $T/tests/test_jlens_vocab_trigger.py $R/probe/test_jlens_vocab_trigger.py.pre_eg
cp $E/src/tau2/agent/jlens_backend.py $T/src/tau2/agent/jlens_backend.py
cp $E/tests/test_jlens_vocab_trigger.py $T/tests/test_jlens_vocab_trigger.py
log "errguard install: live jlens_backend.py + tests = tmp_eg version (adds rewrite_gate 'after_error' + telemetry keys gate/rank_fired/after_error; $(grep -o '[0-9]* passed' $R/probe/logs/tmp_eg_tests.log) in tmp_eg, src trees otherwise identical); backups probe/*.pre_eg"

cp $P/pool.py $P/pool.py.pre_eg
$R/.venv/bin/python $R/probe/patch_pool_errguard.py $P/pool.py || { cp $P/pool.py.pre_eg $P/pool.py; fail "pool patch anchors"; }
cmp -s $P/pool.py $E/pooleg/pool.py || { cp $P/pool.py.pre_eg $P/pool.py; fail "patched pool differs from the smoke-tested tmp_eg/pooleg copy"; }
cp $P/queue.txt $P/queue.pre_eg.txt
{
  cat $P/queue.txt
  echo "# errguard (fork, h-04, EXPLORATORY): write turn directly after a tool Error -> D7c note regeneration, no rank; seed = suffix"
  for s in 1 2 3 4 5 6; do
    for t in 10 15 17 21; do echo "airline $t errguard_s$s"; done
  done
} > $P/queue.tmp && mv $P/queue.tmp $P/queue.txt
log "errguard install: pool.py patched (backup pool.py.pre_eg, identical to the smoke-tested copy); 24 units appended to queue.txt (backup queue.pre_eg.txt): tasks 10,15,17,21 x seeds 1-6 (EXPLORATORY)"

rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "errguard install: workers w1-w4 started on GPU 5"
(cd $T && setsid nohup bash $R/probe/eg_pairs_loop.sh >> $R/probe/logs/eg_pairs.log 2>&1 < /dev/null &)
log "errguard pairing-invariant loop started (probe/eg_pairs_loop.sh, every 10 min, read-only; status probe/eg_pairs_status.json)"
echo "$(date +%T) INSTALL_EG_DONE"
