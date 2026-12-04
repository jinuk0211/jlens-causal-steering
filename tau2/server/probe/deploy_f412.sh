#!/bin/bash
# Pool v4.12 = v4.11 + third GPU-5 FF slot for phase-S units (h-04 11-18 11:5x).  Tests in tmp_f412, live pool (backup
# pool.py.pre_f412), then the GPU-5 workers w2-w4 restarted on v4.12 between units (GPU 2 unaffected: w5/w6 stay on v4.11).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
cmp -s $P/pool.py $R/tmp_f411/pool.py || { log "pool v4.12: live pool is not v4.11 - nothing deployed"; exit 1; }
mkdir -p $R/tmp_f412 && cp $P/pool.py $R/tmp_f412/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f412.py $R/tmp_f412/pool.py > /dev/null || { log "pool v4.12 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f412/pool.py > $R/probe/logs/pool_f412.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f412.py > $R/probe/logs/test_pool_f412.log 2>&1
grep -q "POOL_F412_TESTS PASS" $R/probe/logs/test_pool_f412.log || { log "pool v4.12 tests FAILED (probe/logs/test_pool_f412.log); nothing deployed"; exit 1; }
cp $P/pool.py $P/pool.py.pre_f412 && cp $R/tmp_f412/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f412/pool.py || { cp $P/pool.py.pre_f412 $P/pool.py; log "pool v4.12 copy FAILED"; exit 1; }
log "scheduling (h-04 11-18 11:5x, h-c4 finding, no decision change): pool v4.12 = v4.11 + a third GPU-5 FF slot for PHASE-S units only (phase-S sadi/iti had effectively one GPU-5 FF slot since 10:30 because CAST held the other; sadi_s10 stuck at 16, iti_s10 at 15). Measured first (pilot/h3_runs): max FF peak on GPU 5 = 12.90 GiB (cast, n 22; sadi max 12.86 n 39; iti max 12.57 n 39), max reserved_after since v4.7 = 7.88 GiB (n 114) -> 3 x (12.90 + 0.5) = 40.2 GiB <= 45 (capacity 47.4) -> proceed. Rule: a phase-S FF unit may hold up to 3 GPU-5 FF slots; a phase-E FF unit starts only while < 2 slots are held in total (retail FF peaks not measured yet; to be decided with the same formula); slots taken under a mutex. CAST caps unchanged (strict 1 while sadi/iti claimable, relaxed 2); GPU 2 unchanged (1 exclusive slot, makespan rule); MAX_PROCS unchanged (3 GPU-5 processes, so with 3 FF the GPU-5 non-FF stream pauses). Backup pool.py.pre_f412, diff probe/logs/pool_f412.diff, tests probe/logs/test_pool_f412.log PASS. GPU-5 workers w2-w4 restart on v4.12 between units; w5/w6 stay on v4.11 (identical on GPU 2)"
for w in w2 w3 w4; do touch $P/STOP_$w; done
pending="w2 w3 w4"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      (cd $P && PILOT_GPU=5 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.12 (GPU 5)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F412_DONE
