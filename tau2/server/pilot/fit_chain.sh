#!/usr/bin/env bash
# Wait for the airline train detect + fitx units, free one worker slot, fit the 4 baselines, restore the slot.
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_VISIBLE_DEVICES=5
P=$R/pilot
cd $R/tau2-bench
ready() {
  $R/.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
TRAIN = ["0","1","3","4","5","7","9","10","11","12","14","15","17","20","21","23","27","28","36","38","39","40","41","42"]
us = [("airline", t, c) for t in TRAIN for c in ("detect", "fitx")]
left = [u for u in us if pool.state(u) not in ("done", "failed", "skip")]
print(len(left)); sys.exit(0 if not left else 1)
PY
}
until ready > $P/logs/fit_wait.txt; do sleep 120; done
echo "$(date +%T) train units done, stopping w4" 
touch $P/STOP_w4
until grep -q "STOP file, exiting" $P/logs/w4.units.log 2>/dev/null; do sleep 30; done
echo "$(date +%T) fitting"
nice -n 5 $R/.venv/bin/python $P/fit_baselines.py
echo "$(date +%T) fit exit $?"
touch $R/artifacts/FIT_DONE
rm -f $P/STOP_w4
cd $P && (nohup bash worker.sh w4 >> logs/w4.log 2>&1 < /dev/null &)
echo "$(date +%T) FIT_CHAIN_DONE"
