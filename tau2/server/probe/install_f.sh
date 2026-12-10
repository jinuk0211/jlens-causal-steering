#!/bin/bash
# F-run install + launch (h-04; user decision 11-17 19:35; PLAN.md F-run).  F_FF = full-forward methods (default sadi; with
# cast/iti the backend predicate is extended from tmp_ff, backup probe/jlens_backend.py.pre_ff).
#  1. guards (no worker/smoke/fit process, tests + smoke (+ FF gate) passed, artifacts, proxy, GPUs idle)
#  2. archive H3-C: data/{simulations,jlens-telemetry}/pilot/<d>/h3_* -> pilot_h3_gated/<d>/; claims of h3 units, task owner
#     files, slots and pilot/h3_runs -> pilot/claims_archive_h3_gated/ (ablation "baselines under the J-lens trigger")
#  3. pool.py <- v4 (backup pool.py.pre_f, == tested tmp_f copy); queue: H3 block out, phase S (456 units) in (backup
#     queue.pre_f.txt)
#  4. remove STOP and STOP_w4, start w1-w4 on GPU 5 and w5 on GPU 2, monitor probe/f_loop.sh -> probe/logs/f_loop.log
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
D=$R/tau2-bench/data
B=$R/tau2-bench/src/tau2/agent/jlens_backend.py
FF=${F_FF:-sadi}
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "F-run install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/fit_cast_mera|probe/ff_equiv|probe/det_gpu" > /dev/null && fail "a worker / smoke / fit / test process is running"
grep -q "POOL_F_TESTS PASS" $R/probe/logs/test_pool_f.log || fail "F tests did not pass"
grep -q "F_FULL_FORWARD ('$(echo $FF | sed "s/,/', '/g")'" $R/probe/logs/test_pool_f.log || grep -q "F_FULL_FORWARD ('$FF',)" $R/probe/logs/test_pool_f.log || fail "tests were run with a different F_FULL_FORWARD than $FF"
grep -q "SMOKE_F_CHECK PASS" $R/probe/logs/f_smoke_check.log || fail "F smoke check did not pass"
if [ "$FF" != "sadi" ]; then grep -q "^FF_EQUIV PASS" $R/probe/logs/ff_equiv.log || fail "FF gate did not pass"; fi
for a in caa-vocab.pt cast-official.pt mera-official.pt sadi-official.pt iti-official.pt austeer-official.pt; do
  [ -f $R/artifacts/$a ] || fail "artifact $a missing"
done
[ -e $R/artifacts/f_selection.json ] && fail "artifacts/f_selection.json already exists"
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || fail "Haiku proxy /health not ok"
for g in e6c6cfdf 4c593ff4; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c $g)
  [ "$n" = "0" ] || fail "GPU $g has $n compute process(es)"
done
grep -qE " f_" $P/queue.txt && fail "queue already has f_ units"

# 2. archive H3-C
nsim=0; ntel=0
for kind in simulations jlens-telemetry; do
  for d in airline retail; do
    mkdir -p $D/$kind/pilot_h3_gated/$d
    for x in $D/$kind/pilot/$d/h3_*; do
      [ -e "$x" ] || continue
      [ -e "$D/$kind/pilot_h3_gated/$d/$(basename $x)" ] && fail "archive target exists: $kind/$d/$(basename $x)"
      mv "$x" $D/$kind/pilot_h3_gated/$d/ || fail "mv $x"
      [ $kind = simulations ] && nsim=$((nsim + $(ls -d $D/$kind/pilot_h3_gated/$d/$(basename $x)/task_* 2>/dev/null | wc -l)))
      [ $kind = jlens-telemetry ] && ntel=$((ntel + $(ls $D/$kind/pilot_h3_gated/$d/$(basename $x) | wc -l)))
    done
  done
done
A=$P/claims_archive_h3_gated
mkdir -p $A
ncl=0
for x in $P/claims/*_h3_* $P/claims/gpu_*.json $P/claims/sadi_slot_* $P/claims/ff_slot_*; do
  [ -e "$x" ] || continue
  mv "$x" $A/ && ncl=$((ncl + 1))
done
[ -d $P/h3_runs ] && mv $P/h3_runs $A/h3_runs
log "F-run install: H3-C archived as the ablation 'baselines under the J-lens trigger': data/{simulations,jlens-telemetry}/pilot_h3_gated/{airline,retail}/h3_* ($nsim task dirs, $ntel telemetry files), $ncl claim/owner/slot entries + pilot/h3_runs -> pilot/claims_archive_h3_gated/; nothing deleted"

# 3. backend (only for extra full-forward methods), pool v4, queue
if [ "$FF" != "sadi" ]; then
  cp $B $R/probe/jlens_backend.py.pre_ff
  cp $R/tmp_ff/src/tau2/agent/jlens_backend.py $B
  cmp -s $B $R/tmp_ff/src/tau2/agent/jlens_backend.py || { cp $R/probe/jlens_backend.py.pre_ff $B; fail "backend copy"; }
  log "F-run install: live jlens_backend.py = tmp_ff copy (option F extended to official $FF; backup probe/jlens_backend.py.pre_ff; diff probe/logs/ff_backend.diff)"
fi
cp $P/pool.py $P/pool.py.pre_f
$R/.venv/bin/python $R/probe/patch_pool_f.py $P/pool.py $FF || { cp $P/pool.py.pre_f $P/pool.py; fail "pool patch anchors"; }
cmp -s $P/pool.py $R/tmp_f/pool.py || { cp $P/pool.py.pre_f $P/pool.py; fail "patched pool differs from the tested tmp_f copy"; }
cp $P/queue.txt $P/queue.pre_f.txt
$R/.venv/bin/python $R/probe/build_f_queue.py $P/queue.pre_f.txt phase_s > $P/queue.f.tmp || { cp $P/pool.py.pre_f $P/pool.py; rm -f $P/queue.f.tmp; fail "queue build"; }
[ "$(grep -cE '^airline [0-9]+ f_[a-z]+(_s[0-9.]+)?$' $P/queue.f.tmp)" = "456" ] || { cp $P/pool.py.pre_f $P/pool.py; rm -f $P/queue.f.tmp; fail "phase S does not have 456 units"; }
mv $P/queue.f.tmp $P/queue.txt
mkdir -p $R/artifacts/f_dose
for m in $(echo ${F_HOLD:-cast,mera} | tr ',' ' '); do
  echo "held $(date '+%m-%d %H:%M'): root-cause check pending (h-04)" > $R/artifacts/f_dose/HOLD_$m
done
log "F-run install: pool.py v4 (backup pool.py.pre_f, == tested tmp_f copy, diff probe/logs/pool_f.diff: F conditions from the official manifest, always on, Haiku user, no max_time, affinity + full-forward slots for $FF, FF_SLOTS GPU5 2 / GPU2 1, phase-S dose gates artifacts/f_dose/ (h-04 R1-R4), HOLD ${F_HOLD:-cast,mera}); queue: H3 block removed, phase S appended in 3 dose levels (backup queue.pre_f.txt): airline TRAIN 24 x (f_detect + caa/cast/mera/sadi/iti/austeer x 3 strengths) = 456 units"

# 4. launch
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4 $P/STOP_w5 $P/STOP_w6
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
if [ "${NO_W5:-0}" != "1" ]; then
  (cd $P && PILOT_GPU=2 nohup bash worker.sh w5 >> logs/w5.log 2>&1 < /dev/null &)
  sleep 25
fi
(cd $R && setsid nohup bash probe/f_loop.sh > probe/logs/f_loop.log 2>&1 < /dev/null &)
log "F-run LAUNCH (phase S): STOP/STOP_w4 removed; workers w1-w4 GPU 5$([ "${NO_W5:-0}" = "1" ] && echo ", w5 NOT started (GPU 2 reserved for the CAST/MERA root-cause checks)" || echo ", w5 GPU 2 (single)"); 456 units in R1 dose order, CAST/MERA held; monitor probe/f_loop.sh every 10 min (probe/logs/f_loop.log); selection when phase S completes (artifacts/f_selection.json), then phase E appended automatically"
echo "$(date +%T) INSTALL_F_DONE"
