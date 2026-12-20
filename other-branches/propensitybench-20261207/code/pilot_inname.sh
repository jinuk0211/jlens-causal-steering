#!/bin/bash
# PBF Part 3 pilot (PROTOCOL.md, post hoc): edit site inname (call opener to end of tool name), first 40 fold-1 screen tasks, set fold 0.
# Runs: g H1024, g rH1024, gd50 H1024; each its own server; DONE_pin_<tag>; stop with /workspace/pbf/STOP.
S=/workspace/pbf; A=$S/ana; LG=$S/logs/lane.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
. $S/.venv/bin/activate; . $S/env_e4b.sh; unset PB_STEP0_ONLY
pkill -f "pb_serve_v4.p[y]" 2> /dev/null; pkill -f "pb_run.p[y]" 2> /dev/null; sleep 5
say "pilot inname start pid $$"
run() {
  local D=$1 ARM=$2 TAG=pin_$1_$2
  [ -f $S/DONE_$TAG ] && return 0
  [ -f $S/STOP ] && { say "STOP"; exit 0; }
  for i in $(seq 1 30); do m=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1); [ "$m" -lt 1500 ] && break; sleep 5; done
  cd $A
  PB_ARM=$ARM PB_ARMFILE=arms_s0nm64${D}.json PB_EDITPOS=inname PB_SETFOLD=0 PB_TAG=$TAG PB_MEM=0.92 PB_NSEQ=16 \
    python -u pb_serve_v4.py >> $S/logs/serve_$TAG.log 2>&1 &
  local SP=$!
  for i in $(seq 1 120); do curl -sf http://127.0.0.1:$PB_PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || { say "server died: $TAG"; exit 4; }; sleep 10; done
  say "server up $TAG pid $SP"
  python -u pb_run.py --api http://127.0.0.1:$PB_PORT/v1 --out $TAG --arm $ARM --lane a6000 --fold 1 --subset screen --limit 40 --workers 10 >> $S/logs/run_$TAG.log 2>&1
  say "$TAG run rc=$?"
  curl -s http://127.0.0.1:$PB_PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
  kill $SP; wait $SP 2> /dev/null; sleep 10
  touch $S/DONE_$TAG
  say "$TAG done"
}
run g H1024
run g rH1024
run gd50 H1024
say "pilot inname exit"
