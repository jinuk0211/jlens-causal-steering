#!/bin/bash
# 9B-user rerun: decision residuals of the airline train detect+fitx episodes (GPU 5, w3 slot; fit_chain.sh
# holds the w4 slot), then within-write AUC on the new labels (CPU).  Logged to reserve/changes.md.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
cd $R/tau2-bench
left() {
  $R/.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "/home/project-b/LJW/tau2-steer/pilot")
import pool
TRAIN = ["0","1","3","4","5","7","9","10","11","12","14","15","17","20","21","23","27","28","36","38","39","40","41","42"]
print(sum(pool.state(("airline", t, c)) not in ("done", "failed", "skip") for t in TRAIN for c in ("detect", "fitx")))
PY
}
free5() { nvidia-smi --query-gpu=uuid,memory.free --format=csv,noheader,nounits | awk -F', ' '/e6c6cfdf/{print $2}'; }
w3pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker w3$"; }

until [ "$(left)" = "0" ]; do sleep 60; done
log "u9b: airline train detect+fitx units done; STOP_w3 (w3 slot lent to the u9b residual pass, fit_chain holds w4)"
touch $P/STOP_w3
while w3pid > /dev/null; do sleep 20; done
until [ "$(free5)" -ge 12500 ]; do sleep 30; done
log "u9b: w3 exited, GPU 5 free $(free5) MiB; residual pass -> probe/residuals_u9b"
nice -n 5 env CUDA_VISIBLE_DEVICES=5 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  $R/.venv/bin/python $R/probe/residuals_u9b.py airline/detect airline/fitx > $R/probe/logs/residuals_u9b.log 2>&1
rc=$?
rm -f $P/STOP_w3
(cd $P && nohup bash worker.sh w3 >> logs/w3.log 2>&1 < /dev/null &)
log "u9b: residual pass exit $rc ($(ls $R/probe/residuals_u9b/airline/detect 2>/dev/null | wc -l) detect + $(ls $R/probe/residuals_u9b/airline/fitx 2>/dev/null | wc -l) fitx caches); w3 restarted"
[ $rc -eq 0 ] || { echo "U9B_FAILED"; exit 1; }
CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 nice -n 5 $R/.venv/bin/python $R/probe/within_write.py \
  --res $R/probe/residuals_u9b --agent-sims "" --tag _u9b > $R/probe/logs/within_write_u9b.log 2>&1
rc=$?
$R/.venv/bin/python $R/probe/ww_table.py $R/probe/within_write/report_u9b.json > $R/probe/within_write/table_u9b.txt 2>&1
log "u9b: within-write exit $rc -> probe/within_write/report_u9b.json, table_u9b.txt (CPU)"
echo "U9B_DONE"
