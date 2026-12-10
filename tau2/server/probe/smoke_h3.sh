#!/bin/bash
# H3-C group smoke: TRAIN airline task ${1:-9}, the six h3 conditions at once through the patched tmp_h3/pool.py main loop
# (barrier, claims, user health guard) with its own pilot dir probe/smoke_h3_pilot and outputs pilot_smoke_h3/;
# s1-s4 on GPU 5, s5-s6 on GPU 2.  Then the pairing check (probe/h3_pairs.py) and the degeneration monitor.
R=/home/project-b/LJW/tau2-steer
T=${1:-9}
S=$R/probe/smoke_h3_pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
for g in e6c6cfdf 4c593ff4; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c $g)
  [ "$n" = "0" ] || { log "H3 smoke not started: GPU $g has $n compute process(es)"; exit 1; }
done
pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null && { log "H3 smoke not started: a pilot worker is running"; exit 1; }
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || { log "H3 smoke not started: Haiku proxy /health not ok"; exit 1; }
grep -q "POOL_H3_TESTS PASS" $R/probe/logs/test_pool_h3.log || { echo "dry-run tests did not pass"; exit 1; }
[ -e $S ] && mv $S $S.$(date +%H%M%S)
mkdir -p $S/claims $S/logs
for c in h3_detect h3_jlens h3_caa h3_sadi h3_iti h3_austeer; do echo "airline $T $c"; done > $S/queue.txt
log "H3 group smoke started: TRAIN airline task $T x 6 h3 conditions at once (patched tmp_h3/pool.py main loop, group barrier), s1-s4 GPU 5, s5-s6 GPU 2, Haiku user v4.1, outputs pilot_smoke_h3/"
cd $R/tau2-bench
for w in s1 s2 s3 s4 s5 s6; do
  g=5; [ $w = s5 ] || [ $w = s6 ] && g=2
  CUDA_VISIBLE_DEVICES=$g TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/smoke_h3_worker.py $w > $S/logs/$w.log 2>&1 &
  sleep 25
done
wait
grep -h " start \| done \| FAILED \|group \|error\|exit code" $S/logs/s*.units.log
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/h3_pairs.py --prefix pilot_smoke_h3 --tasks airline:$T --out h3_smoke_pairs > $R/probe/logs/h3_smoke_pairs.log 2>&1
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/h3_monitor.py --prefix pilot_smoke_h3 --queue $S/queue.txt --claims $S/claims --out h3_smoke_monitor > $R/probe/logs/h3_smoke_monitor.log 2>&1
log "H3 group smoke done: $(tail -1 $R/probe/logs/h3_smoke_pairs.log | cut -c1-900) || $(tail -1 $R/probe/logs/h3_smoke_monitor.log | cut -c1-700)"
echo SMOKE_H3_DONE
