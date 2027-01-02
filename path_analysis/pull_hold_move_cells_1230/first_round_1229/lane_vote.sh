#!/bin/bash
# one card, 9B scoring or writing. usage: lane_vote.sh GPU score|write SHARD N ; stop: touch STOP_FILL (what runs goes on)
G=$1; M=$2; S=$3; N=$4; cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python; D=am9_vote; L=qlog/vote_${M}_g$G.log
say() { echo "$(date '+%F %T') g$G $M $*" >> vote.log; }
for i in 1 2 3; do
  [ -e STOP_FILL ] && { say "stopped"; exit 0; }
  grep -q "WEIGHTS CHANGED" $L 2>/dev/null && { say "FAILED: weights changed"; exit 1; }
  say "start $i"; $PY -u cptn_am9_vote.py --model=q9 $M $D $S $N >> $L 2>&1; rc=$?
  say "rc=$rc"; [ $rc = 0 ] && { touch $D/${M}_g$G.ok; say "done"; exit 0; }
  for c in $D/claims_g$G/*; do [ -e "$c" ] && rm -f "$D/claims/$(basename "$c")" "$c"; done
  sleep 10
done
say "FAILED"; exit 1
