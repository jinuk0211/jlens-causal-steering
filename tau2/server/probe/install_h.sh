#!/bin/bash
# H1 install (h-04, after the H0 smoke transcript was approved): live pool.py <- tmp_h/poolh (backup pool.py.pre_h;
# dry-run tests and smoke must have passed), worker.sh takes PILOT_GPU (default 5; backup worker.sh.pre_h),
# 100 hdetect units appended (airline 50 + retail 50 in the detect order, domains interleaved),
# w1-w4 on GPU 5 and w5-w6 on GPU 2.  The backend is unchanged.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
fail() { log "H1 install FAILED: $*"; exit 1; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
pgrep -u "$(id -u)" -f "pilot/pool.py --worker|probe/smoke_|probe/d7_dose" > /dev/null && fail "a worker / smoke / dose process is running"
grep -q "POOL_H_TESTS PASS" $R/probe/logs/test_pool_h.log || fail "pool dry-run tests did not pass"
grep -q "SMOKE_H_DONE" $R/probe/logs/smoke_h.log || fail "smoke not done"
curl -s -m 10 http://127.0.0.1:18091/health | grep -q '"ok": true' || fail "Haiku proxy /health not ok"
for g in e6c6cfdf 4c593ff4; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c $g)
  [ "$n" = "0" ] || fail "GPU $g has $n compute process(es)"
done
cp $P/pool.py $P/pool.py.pre_h
$R/.venv/bin/python $R/probe/patch_pool_h.py $P/pool.py || { cp $P/pool.py.pre_h $P/pool.py; fail "pool patch anchors"; }
cmp -s $P/pool.py $R/tmp_h/poolh/pool.py || { cp $P/pool.py.pre_h $P/pool.py; fail "patched pool differs from the tested tmp_h/poolh copy"; }
cp $P/worker.sh $P/worker.sh.pre_h
sed -i 's|^# usage: bash worker.sh <name>   (GPU 5 only)$|# usage: [PILOT_GPU=2] bash worker.sh <name>   (GPU 5 by default; pool.py checks the device UUID)|; s|^export CUDA_VISIBLE_DEVICES=5$|export CUDA_VISIBLE_DEVICES=${PILOT_GPU:-5}|' $P/worker.sh
grep -q 'CUDA_VISIBLE_DEVICES=${PILOT_GPU:-5}' $P/worker.sh || { cp $P/worker.sh.pre_h $P/worker.sh; cp $P/pool.py.pre_h $P/pool.py; fail "worker.sh edit"; }
cp $P/queue.txt $P/queue.pre_h.txt
$R/.venv/bin/python - "$P/queue.txt" > $P/queue.h.tmp <<'PYEOF' || { cp $P/pool.py.pre_h $P/pool.py; cp $P/worker.sh.pre_h $P/worker.sh; fail "queue build"; }
import sys
from pathlib import Path
text = Path(sys.argv[1]).read_text()
order = {"airline": [], "retail": []}
for line in text.splitlines():
    line = line.split("#")[0].strip()
    if line:
        d, t, c = line.split()
        if c == "detect" and t not in order[d]:
            order[d].append(t)
assert len(order["airline"]) == 50 and len(order["retail"]) == 50, {k: len(v) for k, v in order.items()}
sys.stdout.write(text if text.endswith("\n") else text + "\n")
print("# H1 hdetect (fork, h-04): detect with the Claude Haiku user (PC proxy), no max_time; airline 50 + retail 50 interleaved")
for a, r in zip(order["airline"], order["retail"]):
    print(f"airline {a} hdetect")
    print(f"retail {r} hdetect")
PYEOF
[ "$(grep -c ' hdetect$' $P/queue.h.tmp)" = "100" ] || { cp $P/pool.py.pre_h $P/pool.py; cp $P/worker.sh.pre_h $P/worker.sh; rm -f $P/queue.h.tmp; fail "queue does not have 100 hdetect units"; }
mv $P/queue.h.tmp $P/queue.txt
log "H1 install: pool.py patched (backup pool.py.pre_h, identical to the tested copy; existing conditions' argv unchanged; per-condition user LLM, GPU 2/5 check, user-server health guard); worker.sh takes PILOT_GPU (backup worker.sh.pre_h); 100 hdetect units appended (backup queue.pre_h.txt): airline 50 + retail 50 interleaved, Claude Haiku user, no max_time"
rm -f $P/STOP $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4 $P/STOP_w5 $P/STOP_w6
for w in w1 w2 w3 w4; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
for w in w5 w6; do
  (cd $P && PILOT_GPU=2 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 25
done
log "H1 install: workers w1-w4 started on GPU 5, w5-w6 on GPU 2 (PILOT_GPU=2)"
echo "$(date +%T) INSTALL_H_DONE"
