#!/bin/bash
# Grid-edge withdrawal: live pool back to v4.8 (pool.py.pre_f49); w2-w5 (STOP set by the stopped deploy_f49 loop) restart on v4.8
# as each finishes its current unit; w6 (already on v4.9, harmless without edge units) keeps running.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cp $P/pool.py $P/pool.py.v49 && cp $P/pool.py.pre_f49 $P/pool.py
log "grid-edge withdrawal: live pool reverted to v4.8 (pool.py.pre_f49; the v4.9 file kept as pool.py.v49); the deploy_f49 restart loop stopped; w2-w5 restart on v4.8 between units, w6 stays on v4.9 until the next rolling restart (its only extra is the unused strong-edge mapping)"
pending="w2 w3 w4 w5"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if [ ! -e $P/STOP_$w ]; then continue; fi
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.8 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo RESTART_V48_DONE
