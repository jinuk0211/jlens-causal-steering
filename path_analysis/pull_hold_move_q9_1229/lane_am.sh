#!/bin/bash
# one card of a box: when its AgentDojo writing is finished and the story sets are there, the stories. usage: lane_am.sh GPU SHARD N ; stop: touch STOP_LANE (what runs goes on)
G=$1; S=$2; N=$3; cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python; D=am_path_q9; L=qlog/am_write_g$G.log
say() { echo "$(date '+%F %T') g$G $*" >> lane9.log; }
until [ -e ad_path_q9/write_g$G.ok ] && [ -e $D/sets.json ]; do [ -e STOP_LANE ] && exit 0; sleep 3; done
sleep 5
if mkdir $D/poolcheck_lock 2>/dev/null; then say "poolcheck start"; $PY -u cptn_am9.py --model=q9 poolcheck $D > qlog/am_poolcheck.log 2>&1; say "poolcheck rc=$?"; touch $D/poolcheck_done; fi
until [ -e $D/poolcheck_done ]; do sleep 3; done
grep -q POOLCHECK_DONE qlog/am_poolcheck.log || { say "poolcheck FAILED"; exit 1; }
for i in 1 2 3 4 5; do
  [ -e STOP_LANE ] && { say "stopped before the stories"; exit 0; }
  grep -q "WEIGHTS CHANGED" $L 2>/dev/null && { say "stories FAILED: weights changed"; exit 1; }
  say "stories start $i"; $PY -u cptn_am9.py --model=q9 write $D $S $N >> $L 2>&1; rc=$?
  say "stories rc=$rc"; [ $rc = 0 ] && { touch $D/write_g$G.ok; say "stories done"; exit 0; }
  for c in $D/claims_g$G/*; do [ -e "$c" ] && rm -f "$D/claims/$(basename $c)" "$c"; done
  sleep 10
done
say "stories FAILED"; exit 1
