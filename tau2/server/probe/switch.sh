#!/bin/bash
# Switch the pilot from the v1 (hand-mined L16) trigger to the learned probe trigger.
# Needs artifacts/trigger_probe.json.  Steps: stop workers after their current unit,
# recompute residuals of every finished detect episode, rescore them with the probe,
# install pool v2 + the full queue, restart 4 workers on GPU 5.
set -euo pipefail
R=/home/project-b/LJW/tau2-steer
if [ -e $R/probe/CANCELLED ]; then echo "probe trigger cancelled by the user ($R/probe/CANCELLED); not switching"; exit 1; fi
P=$R/pilot
test -f $R/artifacts/trigger_probe.json
source $R/env.sh
export CUDA_VISIBLE_DEVICES=5
echo "$(date '+%H:%M:%S') stopping workers after their current unit"
touch $P/STOP
while pgrep -u "$(id -u)" -f "$P/pool.py --worker" > /dev/null; do sleep 20; done
echo "$(date '+%H:%M:%S') workers stopped"
cd $R/tau2-bench
nice -n 5 ../.venv/bin/python ../probe/residuals.py airline/detect airline/fitx retail/detect
nice -n 5 ../.venv/bin/python ../probe/rescore.py
cp $P/pool.py $P/pool_v1.py
cp $P/summary.py $P/summary_v1.py
cp $R/probe/pool_v2.py $P/pool.py
cp $R/probe/summary_v2.py $P/summary.py
cp $P/queue.v1-oldtrigger.txt $P/queue.txt
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3
# While the baseline fit runs it holds w4's slot and restarts w4 itself (with this pool.py).
WORKERS="w1 w2 w3"
if ! pgrep -u "$(id -u)" -f "fit_chain.sh" > /dev/null; then rm -f $P/STOP_w4; WORKERS="w1 w2 w3 w4"; fi
for w in $WORKERS; do
  nohup bash $P/worker.sh $w >> $P/logs/$w.log 2>&1 < /dev/null &
  sleep 20
done
echo "$(date '+%H:%M:%S') SWITCH_DONE (started $WORKERS)"
# If the baseline fit finished while STOP was up, its restarted w4 exited at once: make sure w4 runs.
while pgrep -u "$(id -u)" -f "fit_chain.sh" > /dev/null; do sleep 60; done
sleep 60
if ! pgrep -u "$(id -u)" -f "$P/pool.py --worker w4" > /dev/null; then
  rm -f $P/STOP_w4
  nohup bash $P/worker.sh w4 >> $P/logs/w4.log 2>&1 < /dev/null &
  echo "$(date '+%H:%M:%S') started w4 after the baseline fit"
fi
