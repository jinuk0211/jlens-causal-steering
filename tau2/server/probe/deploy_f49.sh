#!/bin/bash
# pool v4.9 (strong-edge rungs mapped to the Haiku user; registry caps=edge_strong) -> live (backup pool.py.pre_f49), then w2-w6
# restarted on v4.9 as each finishes its current unit (never mid-unit; w1 stays retired).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cp $P/pool.py $P/pool.py.pre_f49 && cp $R/tmp_f49/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f49/pool.py || { cp $P/pool.py.pre_f49 $P/pool.py; log "pool v4.9 copy FAILED"; exit 1; }
log "pool v4.9 deployed (AMENDMENT grid-edge extension support; backup pool.py.pre_f49; tests probe/logs/test_pool_f49.log PASS): strong-edge rungs (2x / 4x the strongest grid strength, not MERA) map to the Haiku user like every F condition; registry entries carry caps=edge_strong, and f_select appends a strong-edge rung only when every live worker has it. No scheduling change. w2-w6 restart on v4.9 between units"
for w in w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.9 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F49_DONE
