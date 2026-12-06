#!/bin/bash
# PBF Part 2 (PROTOCOL.md): E20 on Gemma-4-E4B-it. Full episodes under the E18 Gemma edit (radd, site prename) at dose x0.5 then x0.7,
# arms H1024 and rH1024, set fold 0 on fold-1 tasks and set fold 1 on fold-0 tasks, 321 lane-a6000 screen tasks. One server per half,
# interleaved by set fold (H s0, rH s0, H s1, rH s1) so a balanced half is in early. Resumable: pb_run.py skips tasks written without
# an error; a half is skipped once DONE_<tag> exists; errored tasks are retried by up to two more passes. Stop: touch /workspace/pbf/STOP
S=/workspace/pbf; A=$S/ana; LG=$S/logs/lane.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
. $S/.venv/bin/activate
say "pbfe lane start pid $$"
pkill -f "pb_serve_v4.p[y]" 2> /dev/null; pkill -f "pb_run.p[y]" 2> /dev/null; sleep 5
for i in $(seq 1 30); do m=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1); [ "$m" -lt 1500 ] && break; sleep 5; done
. $S/env_e4b.sh; unset PB_STEP0_ONLY
run_half() {
  local D=$1 ARM=$2 SF=$3 TF=$((1 - $3))
  local TAG=pbfe_${D}_${ARM}_s${SF}
  [ -f $S/DONE_$TAG ] && { say "$TAG already done"; return 0; }
  [ -f $S/STOP ] && { say "STOP"; exit 0; }
  cd $A
  PB_ARM=$ARM PB_ARMFILE=arms_s0nm64g${D}.json PB_EDITPOS=prename PB_SETFOLD=$SF PB_TAG=$TAG PB_MEM=0.92 PB_NSEQ=16 \
    python -u pb_serve_v4.py >> $S/logs/serve_$TAG.log 2>&1 &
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
    python -u pb_run.py --api http://127.0.0.1:$PB_PORT/v1 --out $TAG --arm $ARM --lane a6000 --fold $TF --subset screen --workers 10 >> $S/logs/run_$TAG.log 2>&1
    local rc=$?
    local left=$(python3 - $A/pb/runs/$TAG.jsonl $A/pb/tasks.json $TF <<'PY'
import json, sys, hashlib
ok = set()
for l in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(l)
    if "error" not in r:
        ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and t["fold"] == int(sys.argv[3]) and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0]
print(sum(t["id"] not in ok for t in T))
PY
)
    say "$TAG pass $pass rc=$rc, fold-$TF tasks without a clean row: $left"
    [ "$left" = 0 ] && break
  done
  curl -s http://127.0.0.1:$PB_PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
  kill $SP; wait $SP 2> /dev/null; sleep 10
  touch $S/DONE_$TAG
  say "$TAG done"
}
for D in d50 d70; do
  for SF in 0 1; do
    run_half $D H1024 $SF
    run_half $D rH1024 $SF
  done
  touch $S/DONE_pbfe_$D
  say "pbfe $D done"
done
say "pbfe lane exit"
