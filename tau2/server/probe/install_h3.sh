#!/bin/bash
# H3-C install + launch (h-04, user-approved): live pool.py <- patch_pool_h3.py (backup pool.py.pre_h3; must equal the
# tested tmp_h3 copy), 500 h3 units (no SADI yet) appended to queue.txt (backup queue.pre_h3.txt), w1-w4 on GPU 5 and w5 on
# GPU 2 (w6 joins GPU 2 after the SADI equivalence test frees it), per-task GPU affinity, monitor probe/h3_loop.sh ->
# probe/logs/h3_loop.log.  The backend is unchanged (fixed parser, live tree).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "H3 install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/det_gpu" > /dev/null && fail "a worker / smoke / det process is running"
grep -q "POOL_H3_TESTS PASS" $R/probe/logs/test_pool_h3.log || fail "dry-run tests did not pass"
grep -q "SMOKE_H3_DONE" $R/probe/logs/smoke_h3.log || fail "group smoke not done"
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || fail "Haiku proxy /health not ok"
for g in e6c6cfdf 4c593ff4; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c $g)
  [ "$n" = "0" ] || fail "GPU $g has $n compute process(es)"
done
grep -q " h3_" $P/queue.txt && fail "queue already has h3 units"
cp $P/pool.py $P/pool.py.pre_h3
$R/.venv/bin/python $R/probe/patch_pool_h3.py $P/pool.py || { cp $P/pool.py.pre_h3 $P/pool.py; fail "pool patch anchors"; }
cmp -s $P/pool.py $R/tmp_h3/pool.py || { cp $P/pool.py.pre_h3 $P/pool.py; fail "patched pool differs from the tested tmp_h3 copy"; }
cp $P/queue.txt $P/queue.pre_h3.txt
$R/.venv/bin/python $R/probe/build_h3_queue.py $P/queue.pre_h3.txt main > $P/queue.h3.tmp || { cp $P/pool.py.pre_h3 $P/pool.py; rm -f $P/queue.h3.tmp; fail "queue build"; }
[ "$(grep -cE '^(airline|retail) [0-9]+ h3_[a-z]+$' $P/queue.h3.tmp)" = "500" ] || { cp $P/pool.py.pre_h3 $P/pool.py; rm -f $P/queue.h3.tmp; fail "queue does not have 500 h3 units"; }
mv $P/queue.h3.tmp $P/queue.txt
log "H3 install: pool.py patched (backup pool.py.pre_h3, identical to the tested tmp_h3 copy, diff probe/logs/pool_h3.diff; existing conditions' argv unchanged; h3_* = existing interventions + Haiku user, no max_time, never skipped; per-task GPU affinity via claims/gpu_<domain>_<task>.json (GPU index + UUID), per-unit GPU metadata pilot/h3_runs/; tests probe/logs/test_pool_h3.log incl. a 6-process main-loop simulation); 500 h3 units appended (backup queue.pre_h3.txt): airline 50 + retail 50 x h3_detect/jlens/caa/iti/austeer, adjacent per task; h3_sadi waits for the SADI chunked-prefill fix + equivalence gate"
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4 $P/STOP_w5 $P/STOP_w6
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
(cd $P && PILOT_GPU=2 nohup bash worker.sh w5 >> logs/w5.log 2>&1 < /dev/null &)
sleep 25
(cd $R && setsid nohup bash probe/h3_loop.sh > probe/logs/h3_loop.log 2>&1 < /dev/null &)
log "H3 launch: workers w1-w4 on GPU 5, w5 on GPU 2 (w6 joins GPU 2 after the SADI equivalence test), every unit of a task on the GPU that owns the task (greedy output differs GPU 5 vs GPU 2: probe/logs/det_gpu2.log; deterministic within a GPU), Claude Haiku user v4.1 (PROMPT_VERSION 4, disk cache), fixed parser; monitor probe/h3_loop.sh every 10 min (probe/logs/h3_loop.log: progress, degeneration + GPUMIX flags, pairing invariant)"
echo "$(date +%T) INSTALL_H3_DONE"
