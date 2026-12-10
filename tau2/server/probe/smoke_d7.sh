#!/bin/bash
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
free5() { nvidia-smi --query-gpu=uuid,memory.free --format=csv,noheader,nounits | awk -F', ' '/e6c6cfdf/{print $2}'; }
w3pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker w3$"; }
log "D7 smoke: STOP_w3 (slot lent for 2 smoke episodes, task ${SMOKE_TASK:-41} ${SMOKE_CONDS:-d7gate,d7always}, tmp_d7 tree via PYTHONPATH, outputs pilot_smoke/)"
touch $P/STOP_w3
while w3pid > /dev/null; do sleep 15; done
until [ "$(free5)" -ge 12000 ]; do sleep 20; done
cd $R/tau2-bench
nice -n 5 env CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data PYTHONPATH=$R/tmp_d7/src \
  PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $R/.venv/bin/python $R/probe/smoke_d7.py > $R/probe/logs/smoke_d7_${SMOKE_TASK:-41}.log 2>&1
rc=$?
rm -f $P/STOP_w3
(cd $P && nohup bash worker.sh w3 >> logs/w3.log 2>&1 < /dev/null &)
log "D7 smoke: exit $rc (probe/logs/smoke_d7_${SMOKE_TASK:-41}.log); w3 restarted"
echo SMOKE_SH_DONE
