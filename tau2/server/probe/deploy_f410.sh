#!/bin/bash
# Pool v4.10 = v4.8 + relaxed CAST cap (h-04 11-18 10:0x, scheduling only).  Tests in tmp_f410, live pool (backup pool.py.pre_f410),
# the restart_v48 loop stopped, then w2-w6 restarted on v4.10 as each finishes its current unit (never mid-unit; w1 stays retired).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cmp -s $P/pool.py $P/pool.py.pre_f49 || { log "pool v4.10: live pool is not v4.8 - nothing deployed"; exit 1; }
mkdir -p $R/tmp_f410 && cp $P/pool.py $R/tmp_f410/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f410.py $R/tmp_f410/pool.py > /dev/null || { log "pool v4.10 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f410/pool.py > $R/probe/logs/pool_f410.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f410.py > $R/probe/logs/test_pool_f410.log 2>&1
grep -q "POOL_F410_TESTS PASS" $R/probe/logs/test_pool_f410.log || { log "pool v4.10 tests FAILED (probe/logs/test_pool_f410.log); nothing deployed"; exit 1; }
for p in $(pgrep -u $(id -u) -f "^bash probe/restart_v48.sh"); do ps -o args= --ppid $p | grep -q pool.py || kill $p; done
cp $P/pool.py $P/pool.py.pre_f410 && cp $R/tmp_f410/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f410/pool.py || { cp $P/pool.py.pre_f410 $P/pool.py; log "pool v4.10 copy FAILED"; exit 1; }
log "scheduling change (h-04 11-18 10:0x, no decision change; CAST is the critical path): pool v4.10 = v4.8 + relaxed CAST cap (backup pool.py.pre_f410 = v4.8, diff probe/logs/pool_f410.diff, tests probe/logs/test_pool_f410.log PASS incl. sims: only CAST + non-FF claimable -> 2 CAST at once on GPU 5; with sadi claimable -> <= 1 CAST until the last sadi start): the CAST cap rises to the GPU's FF slot count (GPU 5: 2, GPU 2: 1 exclusive) whenever the claiming worker sees no claimable sadi / iti / other FF unit; while one is claimable the 1-CAST cap stays. Caps: claims/cap_cast_gpu<g> (strict) + cap_cast_gpu<g>_<k> under a mutex; a strict claim is refused while any cap is held. Memory under MAX_PROCS 3: 2 CAST (12.9 GiB peak) + 1 non-FF ~ 40 of 47.4 GiB. The restart_v48 loop stopped; w2-w6 restart on v4.10 between units (w6 leaves v4.9)"
for w in w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.10 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F410_DONE
