#!/bin/bash
# Zip-fix deploy (after H1 100/100, tests + smoke reported to h-04): archive retail hdetect (sims, telemetry, claims) to
# pilot_hdetect_zipbug, live jlens_backend.py <- tmp_zip copy (backup probe/jlens_backend.py.pre_zipfix), restart w1-w4 on
# GPU 5 and w5-w6 on GPU 2 for the 50 retail hdetect reruns, new progress loop (probe/logs/h_loop_zip.log).
# Airline hdetect stays (its parses are identical under the fix).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
D=$R/tau2-bench/data
B=$R/tau2-bench/src/tau2/agent/jlens_backend.py
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "zip-fix deploy FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/d7_dose" > /dev/null && fail "a worker / smoke / dose process is running"
grep -q "ZIPFIX_TESTS PASS" $R/probe/logs/test_zipfix.log || fail "zip-fix tests did not pass"
grep -q "SMOKE_ZIP_DONE" $R/probe/logs/smoke_zip.log || fail "zip-fix smoke not done"
cd $R/tau2-bench
mon=$(CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/h_monitor.py 2>&1 | tail -1)
echo "$mon" | grep -q "^hdetect done 100/100 .*running 0, failed 0" || fail "H1 not finished: $mon"
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || fail "Haiku proxy /health not ok"
for g in e6c6cfdf 4c593ff4; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c $g)
  [ "$n" = "0" ] || fail "GPU $g has $n compute process(es)"
done
log "H1 final before the zip-fix archive: $mon"
for kind in simulations jlens-telemetry; do
  src=$D/$kind/pilot/retail/hdetect
  dst=$D/$kind/pilot_hdetect_zipbug/retail/hdetect
  [ -d "$src" ] || fail "$src missing"
  [ -e "$dst" ] && fail "$dst already exists"
  mkdir -p "$(dirname "$dst")" && mv "$src" "$dst" || fail "mv $src"
done
nsim=$(ls -d $D/simulations/pilot_hdetect_zipbug/retail/hdetect/task_* | wc -l)
ntel=$(ls $D/jlens-telemetry/pilot_hdetect_zipbug/retail/hdetect/*.jsonl | wc -l)
mkdir -p $P/claims_archive_hdetect_zipbug
nclaim=0
for c in $P/claims/retail_*_hdetect $P/claims/retail_*_hdetect.*; do
  [ -e "$c" ] || continue
  mv "$c" $P/claims_archive_hdetect_zipbug/ && nclaim=$((nclaim + 1))
done
log "zip-fix archive: retail hdetect (H1, int-zip parser bug) -> data/{simulations,jlens-telemetry}/pilot_hdetect_zipbug/retail/hdetect ($nsim task dirs, $ntel telemetry files), $nclaim claim entries -> pilot/claims_archive_hdetect_zipbug; airline hdetect kept"
[ "$nsim" = "50" ] || fail "archived $nsim retail task dirs, expected 50"
cp $B $R/probe/jlens_backend.py.pre_zipfix
cp $R/tmp_zip/src/tau2/agent/jlens_backend.py $B
cmp -s $B $R/tmp_zip/src/tau2/agent/jlens_backend.py || { cp $R/probe/jlens_backend.py.pre_zipfix $B; fail "backend copy"; }
diff -r -q -x __pycache__ $R/tau2-bench/src $R/tmp_zip/src > /dev/null || { cp $R/probe/jlens_backend.py.pre_zipfix $B; fail "live src differs from tmp_zip beyond the backend"; }
log "zip-fix deploy: live jlens_backend.py = tmp_zip copy (backup probe/jlens_backend.py.pre_zipfix; diff probe/logs/zipfix.diff): XML <parameter> values typed by the tool schema (string stays str, integer int, array items string -> str), JSON tool_call path and untyped params unchanged; probe/test_zipfix.py PASS; replay of all logged agent turns old vs new parser: airline 4,020/4,020 calls identical, retail 571/939 changed (all int->str on string params: product_id 272, find_user_id_by_name_zip.zip 188, modify_pending_order_address.zip 55, get_item_details.item_id 47, modify_user_address.zip 9), 0 unexpected; pytest backend+agent 36 passed on both trees; smoke probe/logs/smoke_zip.log (TRAIN retail 0, gate (a)-(c) checked per h-04); queue and conditions unchanged"
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4 $P/STOP_w5 $P/STOP_w6
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
for w in w5 w6; do
  (cd $P && PILOT_GPU=2 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "zip-fix rerun: workers w1-w4 on GPU 5, w5-w6 on GPU 2 (PILOT_GPU=2) for the 50 retail hdetect units (fixed parser, Claude Haiku user v3, no max_time)"
(cd $R && setsid nohup bash probe/h_loop.sh > probe/logs/h_loop_zip.log 2>&1 < /dev/null &)
echo "$(date +%T) DEPLOY_ZIP_DONE"
