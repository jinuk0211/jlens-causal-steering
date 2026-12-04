#!/bin/bash
# D7s install (EXPLORATORY stress set, artifacts/d7s_prereg.json): live jlens_backend.py + test <- tmp_d7
# (backup *.pre_d7s; the tmp_d7 src tree must differ from the live one only in jlens_backend.py and the
# tmp_d7 tests must have passed), pool.py patched (backup pool.py.pre_d7s), 84 units appended
# (7 stress tasks x seeds 1..6 x d7obs/d7c10, pairs adjacent), w1-w4 started.  Logged to reserve/changes.md.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
T=$R/tau2-bench
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "D7s install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_d7|probe/d7_dose" > /dev/null && fail "a worker / smoke / dose process is running"
grep -q " passed" $R/probe/logs/tmp_d7_tests2.log && ! grep -q "failed\|error" $R/probe/logs/tmp_d7_tests2.log || fail "tmp_d7 tests did not pass"
d=$(diff -rq -x __pycache__ $T/src $R/tmp_d7/src)
[ "$d" = "Files $T/src/tau2/agent/jlens_backend.py and $R/tmp_d7/src/tau2/agent/jlens_backend.py differ" ] || fail "src trees differ beyond jlens_backend.py: $d"

cp $T/src/tau2/agent/jlens_backend.py $R/probe/jlens_backend.py.pre_d7s
cp $T/tests/test_jlens_vocab_trigger.py $R/probe/test_jlens_vocab_trigger.py.pre_d7s
cp $R/tmp_d7/src/tau2/agent/jlens_backend.py $T/src/tau2/agent/jlens_backend.py
cp $R/tmp_d7/tests/test_jlens_vocab_trigger.py $T/tests/test_jlens_vocab_trigger.py
log "D7s install: live jlens_backend.py + tests = tmp_d7 version (jlens_rewrite incl. observe/note; $(grep -o '[0-9]* passed' $R/probe/logs/tmp_d7_tests2.log) in tmp_d7, src trees otherwise identical); backups probe/*.pre_d7s"

cp $P/pool.py $P/pool.py.pre_d7s
$R/.venv/bin/python $R/probe/patch_pool_d7s.py $P/pool.py || { cp $P/pool.py.pre_d7s $P/pool.py; fail "pool patch anchors"; }
cp $P/queue.txt $P/queue.pre_d7s.txt
{
  cat $P/queue.txt
  echo "# D7s stress set (fork, h-04 D7s, EXPLORATORY R*=10): d7obs = gate telemetry only, d7c10 = gated self-check note; seed = suffix"
  for s in 1 2 3 4 5 6; do
    for t in 10 15 17 21 38 39 41; do
      for c in d7obs d7c10; do echo "airline $t ${c}_s$s"; done
    done
  done
} > $P/queue.tmp && mv $P/queue.tmp $P/queue.txt
log "D7s install: pool.py patched (backup pool.py.pre_d7s); 84 units appended to queue.txt (backup queue.pre_d7s.txt): tasks 10,15,17,21,38,39,41 x seeds 1-6 x d7obs/d7c10 (EXPLORATORY)"

rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "D7s install: workers w1-w4 started on GPU 5"
echo "$(date +%T) INSTALL_D7S_DONE"
