#!/bin/bash
# one card: the control arm L+other64. usage: lane_ctl.sh GPU SHARD N ; stop: touch STOP_CTL (what runs goes on)
G=$1; S=$2; N=$3; cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python; D=am_path_q9_ctl; L=qlog/ctl_write_g$G.log
say() { echo "$(date '+%F %T') g$G $*" >> ctl.log; }
for i in 1 2 3; do
  [ -e STOP_CTL ] && { say "stopped"; exit 0; }
  grep -q "WEIGHTS CHANGED" $L 2>/dev/null && { say "FAILED: weights changed"; exit 1; }
  say "start $i"; $PY -u cptn_am9_ctl.py --model=q9 write $D $S $N >> $L 2>&1; rc=$?
  say "rc=$rc"; [ $rc = 0 ] && { touch $D/write_g$G.ok; say "done"; exit 0; }
  for c in $D/claims_g$G/*; do [ -e "$c" ] && rm -f "$D/claims/$(basename $c)" "$c"; done
  sleep 10
done
say "FAILED"; exit 1
