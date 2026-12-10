#!/bin/bash
# Install the five-layer trigger (v3) and the steered queue.  Run only after the user's OK.
# 1 HOLD the GPU-5 reservation runner; 2 live code (tested backend) + spec; 3 residuals of the
# detect episodes not cached yet (GPU, two processes); 4 pool v3 + summary; 5 offline rescoring
# (fired sidecars + held-out comparison); 6 full queue + FINAL_QUEUE; 7 workers: 3 now, the 4th
# after db4b finished; 8 release HOLD.  Every step goes to reserve/changes.md.
set -euo pipefail
trap 'echo "- $(date "+%m-%d %H:%M") [tau2-pilot] install_ml FAILED at line $LINENO (reserve/HOLD still set)" >> /home/project-b/LJW/tau2-steer/reserve/changes.md' ERR
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
T=$R/tau2-bench
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot] $*" >> $R/reserve/changes.md; }
[ -z "$(pgrep -u "$(id -u)" -f "$P/pool.py --worker")" ] || { echo "pilot workers are running; aborting"; exit 1; }
touch $R/reserve/HOLD
log "install five-layer trigger v3: HOLD set"

cp $T/src/tau2/agent/jlens_backend.py $R/probe/jlens_backend.py.pre_ml
cp $R/tmp_tau2test/jlens_backend.py $T/src/tau2/agent/jlens_backend.py
cp $R/tmp_tau2test/test_jlens_vocab_trigger.py $T/tests/test_jlens_vocab_trigger.py
cp $R/probe/multilayer/trigger_multilayer_draft.json $R/artifacts/trigger_multilayer.json
$R/.venv/bin/python -c "from jlens_causal.vocab_trigger import MultiLayerTrigger as M; t=M.load('$R/artifacts/trigger_multilayer.json'); print('spec layers', t.observe_layers)"
log "live jlens_backend.py = tested multi-layer version (backup probe/jlens_backend.py.pre_ml); spec artifacts/trigger_multilayer.json (layers 13/20/21/29/30)"

source $R/env.sh
export CUDA_VISIBLE_DEVICES=5
cd $T
nice -n 5 ../.venv/bin/python ../probe/residuals.py airline/detect > $R/probe/logs/residuals_ml_air.log 2>&1 &
A=$!
nice -n 5 ../.venv/bin/python ../probe/residuals.py retail/detect > $R/probe/logs/residuals_ml_ret.log 2>&1 &
B=$!
wait $A; wait $B
log "residual caches complete for airline+retail detect episodes"

cp $P/pool.py $P/pool_v1nl.py
cp $R/probe/pool_v3.py $P/pool.py
cp $P/summary.py $P/summary_v1nl.py
cp $R/probe/summary_v3.py $P/summary.py
OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 CUDA_VISIBLE_DEVICES= nice -n 5 ../.venv/bin/python ../probe/rescore_ml.py | tee $R/probe/logs/rescore_ml.log
log "pool.py = v3 (backup pool_v1nl.py), summary.py = v3; detect episodes rescored into probe/fired_ml (held-out comparison probe/multilayer/heldout_eval.json)"

cp $P/queue.v1-oldtrigger.txt $P/queue.tmp && mv $P/queue.tmp $P/queue.txt
touch $P/FINAL_QUEUE
log "steered queue installed (queue.txt = full queue; jlens/caa/sadi/iti/austeer gated by the five-layer trigger); FINAL_QUEUE touched"

rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
# A 9B episode worker (failvocab/pool9b.py, ~20 GB) may hold GPU 5: the runner stops it after
# FINAL_QUEUE (current episode only).  Until then 2 pilot workers; 3rd/4th after it is gone.
for w in w1 w2; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "workers w1-w2 started on GPU 5"
rm -f $R/reserve/HOLD
log "HOLD released (runner preempts the 9B worker after FINAL_QUEUE)"
until grep -q "9b-h1: preempted run archived" $R/reserve/gpu5.log 2>/dev/null \
      || ! pgrep -u "$(id -u)" -f "failvocab/pool9b.py" > /dev/null; do
  sleep 30
done
sleep 30
for w in w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "9B worker gone: workers w3-w4 started"
echo "$(date +%T) INSTALL_ML_DONE"
