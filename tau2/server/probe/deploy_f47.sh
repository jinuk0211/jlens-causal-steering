#!/bin/bash
# Pool v4.7 (MAX_PROCS per GPU + empty_cache between units; infra only) - tests in tmp_f47, live pool (backup pool.py.pre_f47),
# registry seeded with the live v4.6 workers, then the OOM unit airline_14_f_caa_s2 re-queued once (.failed -> archive), then
# w2-w6 restarted on v4.7 as each finishes its current unit (never mid-unit).  w1 is retired: GPU 5 runs 3 pool processes.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
C=$P/claims
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f47 && cp $P/pool.py $R/tmp_f47/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f47.py $R/tmp_f47/pool.py > /dev/null || { log "pool v4.7 patch FAILED (anchor); nothing deployed"; exit 1; }
diff -u $P/pool.py $R/tmp_f47/pool.py > $R/probe/logs/pool_f47.diff
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$PWD/data $R/.venv/bin/python -u $R/probe/test_pool_f47.py > $R/probe/logs/test_pool_f47.log 2>&1
grep -q "POOL_F47_TESTS PASS" $R/probe/logs/test_pool_f47.log || { log "pool v4.7 tests FAILED (probe/logs/test_pool_f47.log); nothing deployed"; exit 1; }
for w in w1 w2 w3 w4 w5 w6; do
  pid=$(worker_pid $w | head -1); [ -n "$pid" ] || continue
  case $w in w5|w6) g=2 ;; *) g=5 ;; esac
  mkdir -p $C/procs_gpu$g && echo "$pid" > $C/procs_gpu$g/$w
done
cp $P/pool.py $P/pool.py.pre_f47 && cp $R/tmp_f47/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f47/pool.py || { cp $P/pool.py.pre_f47 $P/pool.py; log "pool v4.7 copy FAILED"; exit 1; }
log "OOM fix (h-04 07:5x CUDA OOM on GPU 5, infra only, no decision change): pool v4.7 deployed (backup pool.py.pre_f47, diff probe/logs/pool_f47.diff, tests probe/logs/test_pool_f47.log PASS incl. a sim with 4 GPU-5 workers: one waited without a CUDA context and ran nothing, <= 3 GPU-5 units at once, empty_cache after every unit). Root cause: each pool process keeps a resident model copy (~8.7 GiB allocated + context, idle or not) and reserved memory never shrank between units (no empty_cache: a process that ran an FF unit kept ~13 GiB), so 4 GPU-5 processes left ~10 GiB for activations and 2 FF + 2 non-FF reached 47.2 of 47.4 GiB. Fix: (1) MAX_PROCS = 3 live pool processes on GPU 5 (2 on GPU 2), registered in claims/procs_gpu<g>/ before any CUDA context; a worker over the cap waits until a slot frees; (2) gc.collect + torch.cuda.empty_cache after every unit, before its slot/markers are released; reserved_after_gb in h3_runs. A running-unit count rule with 4 processes was not used: the idle 4th process still holds its model copy, so 2 FF + 1 non-FF + 1 idle stays within ~1 GiB of the limit. Registry seeded with the live v4.6 workers ($(ls $C/procs_gpu5 | tr '\n' ' ')on GPU 5). w1 retired (GPU 5 = w2, w3, w4); PYTORCH_CUDA_ALLOC_CONF unchanged (fragmentation was not the cause)"
mkdir -p $P/claims_failed_archive
if [ -e $C/airline_14_f_caa_s2.failed ]; then
  mv $C/airline_14_f_caa_s2.failed $P/claims_failed_archive/airline_14_f_caa_s2.failed.oom_1118_0749
  [ -d $R/tau2-bench/data/simulations/pilot/airline/f_caa_s2/task_14 ] && cp -r $R/tau2-bench/data/simulations/pilot/airline/f_caa_s2/task_14 $P/claims_failed_archive/airline_14_f_caa_s2.sim_oom
  mkdir -p $P/claims_failed_archive/airline_14_f_caa_s2.tel_oom && cp $R/tau2-bench/data/jlens-telemetry/pilot/airline/f_caa_s2/14-*.jsonl $P/claims_failed_archive/airline_14_f_caa_s2.tel_oom/ 2>/dev/null
  log "retry (ops rule: rerun only the affected unit): airline_14_f_caa_s2 failed by CUDA OOM at 07:49 (w1, GPU 5; 'Task 14 failed permanently after 1 attempts'); .failed marker + partial outputs archived in pilot/claims_failed_archive/ (*.oom_1118_0749, *.sim_oom, *.tel_oom); the unit runs once more on a v4.7 worker. No other CUDA OOM in any worker log since 11-17 21:09 (grep 'CUDA out of memory|OutOfMemoryError': w1.log 2 lines, both this unit)"
fi
for w in w1 w2 w3 w4 w5 w6; do touch $P/STOP_$w; done
pending="w1 w2 w3 w4 w5 w6"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w
      if [ $w = w1 ]; then log "w1 exited after its unit and is retired (GPU 5 runs 3 pool processes: w2, w3, w4)"; continue; fi
      case $w in w5|w6) g=2 ;; *) g=5 ;; esac
      (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.7 (GPU $g)"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
echo DEPLOY_F47_DONE
