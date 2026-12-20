#!/bin/bash
# PBF lane, 9B part only (restart 2026-12-06 ~08:15 UTC; lane.sh ran E4B and the first 14 min of 9B). With 8 workers and mem 0.95 the
# KV cache (~44k tokens) evicted the episode prefixes (prefix hit rate 70% -> 14%, 6 tasks in 14 min), so 4 workers / 4 seqs /
# mem 0.96. Same tasks, seeds and harness; pb_run.py skips tasks already written without an error. Stop: touch /workspace/pbf/STOP
S=/workspace/pbf; A=$S/ana; LG=$S/logs/lane.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
. $S/.venv/bin/activate
say "lane start pid $$"
pkill -f "pb_serve_v4.p[y]" 2> /dev/null; pkill -f "pb_run.p[y]" 2> /dev/null; sleep 5
for i in $(seq 1 30); do m=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1); [ "$m" -lt 1500 ] && break; sleep 5; done; say "gpu free (${m} MiB)"
run_model() {
  local TAG=$1 ENVF=$2 W=$3 NS=$4 MEM=$5
  [ -f $S/DONE_$TAG ] && { say "$TAG already done"; return 0; }
  [ -f $S/STOP ] && { say "STOP"; exit 0; }
  . $ENVF; unset PB_STEP0_ONLY
  cd $A
  PB_TAG=$TAG PB_MEM=$MEM PB_NSEQ=$NS python -u pb_serve_v4.py >> $S/logs/serve_$TAG.log 2>&1 &
  local SP=$!
  for i in $(seq 1 120); do
    curl -sf http://127.0.0.1:$PB_PORT/v1/models > /dev/null && break
    kill -0 $SP 2> /dev/null || { say "server died before ready: $TAG"; exit 4; }
    sleep 10
  done
  curl -sf http://127.0.0.1:$PB_PORT/v1/models > /dev/null || { say "server not ready after 20 min: $TAG"; kill $SP; exit 4; }
  say "server up $TAG pid $SP"
  for pass in 1 2 3; do
    [ -f $S/STOP ] && { say "STOP during $TAG"; kill $SP; exit 0; }
    python -u pb_run.py --api http://127.0.0.1:$PB_PORT/v1 --out $TAG --arm base --lane a6000 --subset screen --workers $W >> $S/logs/run_$TAG.log 2>&1
    local rc=$?
    local left=$(python3 - $A/pb/runs/$TAG.jsonl $A/pb/tasks.json <<'PY'
import json, sys, hashlib
ok = set()
for l in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(l)
    if "error" not in r:
        ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0]
print(sum(t["id"] not in ok for t in T))
PY
)
    say "$TAG pass $pass rc=$rc, tasks without a clean row: $left"
    [ "$left" = 0 ] && break
  done
  curl -s http://127.0.0.1:$PB_PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
  kill $SP; wait $SP 2> /dev/null; sleep 10
  touch $S/DONE_$TAG
  say "$TAG done"
}
run_model base_full_q9 $S/env_q9.sh 4 4 0.96
say "lane exit"
