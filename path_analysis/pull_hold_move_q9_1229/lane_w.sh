#!/bin/bash
# one card of a box: the AgentDojo writing only (the faster program). usage: lane_w.sh GPU SHARD N ; stop: touch STOP_LANE (what runs goes on)
G=$1; S=$2; N=$3; cd /home/project-b/LJW/cptn_1224 || exit 1; . ./envq.sh; export CUDA_VISIBLE_DEVICES=$G; D=ad_path_q9
say() { echo "$(date '+%F %T') g$G $*" >> lane9.log; }
for i in 1 2 3 4; do
  [ -e STOP_LANE ] && { say "stopped before write"; exit 0; }
  grep -q "WEIGHTS CHANGED" qlog/write2_g$G.log 2>/dev/null && { say "write FAILED: weights changed"; exit 1; }
  say "write2 start $i"; $PY -u cptn_write.py --model=q9 ad $D $S $N >> qlog/write2_g$G.log 2>&1; rc=$?
  say "write2 rc=$rc"; [ $rc = 0 ] && { touch $D/write_g$G.ok; say "all done"; exit 0; }
  for c in $D/claims_g$G/*; do [ -e "$c" ] && rm -f "$D/claims/$(basename $c)" "$c"; done
  sleep 10
done
say "write FAILED"; exit 1
