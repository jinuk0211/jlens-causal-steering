#!/bin/bash
# D7 install, after P0: wait until every queued unit is terminal and no pilot worker / fit chain runs,
# back up and replace the live jlens_backend.py + its test (tests must pass, else restore and stop),
# patch pool.py (backup pool.py.pre_d7), append 72 units (24 airline train tasks x d7gate / d7always /
# d7gate10_expl [EXPLORATORY]), start w1-w4.  Every step goes to reserve/changes.md.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
T=$R/tau2-bench
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
cd $T
left() {
  $R/.venv/bin/python - <<'PY' 2>/dev/null
import sys; sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
print(sum(pool.state(u) not in ("done", "failed", "skip") for u in pool.units()))
PY
}
busy() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker|fit_chain.sh|fit_baselines.py|probe/smoke_d7" > /dev/null; }
until [ "$(left)" = "0" ]; do sleep 120; done
while busy; do sleep 30; done
log "D7 install: P0 queue terminal, no pilot worker running"

nice -n 5 env CUDA_VISIBLE_DEVICES=5 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  $R/.venv/bin/python $R/probe/residuals_u9b.py airline/detect > $R/probe/logs/residuals_u9b_heldout.log 2>&1
rc=$?
log "D7 install: residuals_u9b for the remaining airline detect episodes (held-out tasks, pre-registered confirmation (2)) exit $rc; $(ls $R/probe/residuals_u9b/airline/detect | wc -l) detect caches in probe/residuals_u9b (log probe/logs/residuals_u9b_heldout.log)"

cp $T/src/tau2/agent/jlens_backend.py $R/probe/jlens_backend.py.pre_d7
cp $T/tests/test_jlens_vocab_trigger.py $R/probe/test_jlens_vocab_trigger.py.pre_d7
cp $R/tmp_d7/src/tau2/agent/jlens_backend.py $T/src/tau2/agent/jlens_backend.py
cp $R/tmp_d7/tests/test_jlens_vocab_trigger.py $T/tests/test_jlens_vocab_trigger.py
if ! CUDA_VISIBLE_DEVICES= PYTHONPATH=$T/src $R/.venv-test/bin/python -m pytest -q -p no:cacheprovider \
     tests/test_jlens_vocab_trigger.py > $R/probe/logs/install_d7_tests.log 2>&1; then
  cp $R/probe/jlens_backend.py.pre_d7 $T/src/tau2/agent/jlens_backend.py
  cp $R/probe/test_jlens_vocab_trigger.py.pre_d7 $T/tests/test_jlens_vocab_trigger.py
  log "D7 install FAILED: tests did not pass in the live tree (probe/logs/install_d7_tests.log); backend restored, nothing queued"
  exit 1
fi
log "D7 install: live jlens_backend.py = jlens_rewrite version ($(tail -1 $R/probe/logs/install_d7_tests.log)); backups probe/*.pre_d7"

cp $P/pool.py $P/pool.py.pre_d7
if ! $R/.venv/bin/python $R/probe/patch_pool_d7.py $P/pool.py; then
  cp $P/pool.py.pre_d7 $P/pool.py
  log "D7 install FAILED: pool.py patch anchors not found; pool.py restored, nothing queued"
  exit 1
fi
cp $P/queue.txt $P/queue.pre_d7.txt
{
  cat $P/queue.txt
  echo "# D7 (fork, from h-04 D7): d7gate = pre-registered R*=80; d7always = control; d7gate10_expl = EXPLORATORY R*=10"
  for t in 0 1 3 4 5 7 9 10 11 12 14 15 17 20 21 23 27 28 36 38 39 40 41 42; do
    for c in d7gate d7always d7gate10_expl; do echo "airline $t $c"; done
  done
} > $P/queue.tmp && mv $P/queue.tmp $P/queue.txt
log "D7 install: pool.py patched (backup pool.py.pre_d7); 72 units appended to queue.txt (backup queue.pre_d7.txt): d7gate R*=80 (pre-registered), d7always (control), d7gate10_expl R*=10 (EXPLORATORY), 2 trials each, user T=0.7"

rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "D7 install: workers w1-w4 started on GPU 5"
echo "$(date +%T) INSTALL_D7_DONE"
