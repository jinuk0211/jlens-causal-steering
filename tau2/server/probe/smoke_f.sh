#!/bin/bash
# F-run smoke: TRAIN airline task ${1:-9}, f_detect + the six baselines at their middle strength, through the patched
# tmp_f/pool.py main loop (affinity, full-forward slots, user health guard) with its own pilot dir probe/smoke_f_pilot and
# outputs pilot_smoke_f/; workers s1-s4 on GPU 5.  Backend: tau2 from ${SMOKE_SRC:-the live tree} (PYTHONPATH).
# Then probe/f_smoke_check.py and probe/f_monitor.py on the smoke.
R=/home/project-b/LJW/tau2-steer
T=${1:-9}
S=$R/probe/smoke_f_pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c e6c6cfdf)
[ "$n" = "0" ] || { log "F smoke not started: GPU 5 has $n compute process(es)"; exit 1; }
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || { log "F smoke not started: Haiku proxy /health not ok"; exit 1; }
grep -q "POOL_F_TESTS PASS" $R/probe/logs/test_pool_f.log || { echo "F tests did not pass"; exit 1; }
[ -e $S ] && mv $S $S.$(date +%H%M%S)
mkdir -p $S/claims $S/logs
for c in f_detect f_caa_s1 f_cast_s1.5 f_mera_s0.331 f_sadi_s10 f_iti_s10 f_austeer_s20; do echo "airline $T $c"; done > $S/queue.txt
log "F smoke started: TRAIN airline task $T x f_detect + 6 official baselines at middle strength (always on), tmp_f/pool.py main loop, s1-s4 GPU 5, backend ${SMOKE_SRC:-live tree}, outputs pilot_smoke_f/"
cd $R/tau2-bench
for w in s1 s2 s3 s4; do
  CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data PYTHONPATH=${SMOKE_SRC:-} SMOKE_SRC=${SMOKE_SRC:-} nice -n 5 \
    $R/.venv/bin/python $R/probe/smoke_f_worker.py $w > $S/logs/$w.log 2>&1 &
  sleep 20
done
wait
grep -h " start \| done \| FAILED \|error\|exit code" $S/logs/s*.units.log
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/f_smoke_check.py $T > $R/probe/logs/f_smoke_check.log 2>&1
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/f_monitor.py --prefix pilot_smoke_f --queue $S/queue.txt --claims $S/claims \
  --runs $S/h3_runs --out f_smoke_monitor --workers 4 > $R/probe/logs/f_smoke_monitor.log 2>&1
log "F smoke done: $(tail -1 $R/probe/logs/f_smoke_check.log | cut -c1-600) || $(tail -1 $R/probe/logs/f_smoke_monitor.log | cut -c1-1500)"
echo SMOKE_F_DONE
