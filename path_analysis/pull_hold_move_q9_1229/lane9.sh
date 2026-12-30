#!/bin/bash
# one card of a box: scores, then (when sets.json is there) free writing. usage: lane9.sh GPU SHARD N ; stop: touch STOP_LANE (what runs goes on)
G=$1; S=$2; N=$3; cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python; D=ad_path_q9; mkdir -p qlog $D
say() { echo "$(date '+%F %T') g$G $*" >> lane9.log; }
job() {  # NAME CMD: up to 3 tries; an item that a dead try had claimed is given back
  local n=$1 i rc; shift
  for i in 1 2 3; do
    [ -e STOP_LANE ] && { say "stopped before $n"; exit 0; }
    say "$n start $i"; $PY -u "$@" >> qlog/${n}_g$G.log 2>&1; rc=$?
    say "$n rc=$rc"; [ $rc = 0 ] && return 0
    k=$(ls $D/claims_g$G 2>/dev/null | wc -l); [ $k -gt 0 ] && for c in $D/claims_g$G/*; do rm -f "$D/claims/$(basename $c)" "$c"; done
    sleep 10
  done
  say "$n FAILED"; exit 1
}
job score cptn_path.py --model=q9 score $D $S $N; touch $D/score_g$G.ok
until [ -e $D/sets.json ]; do [ -e STOP_LANE ] && exit 0; sleep 3; done
job write cptn_write.py --model=q9 ad $D $S $N; touch $D/write_g$G.ok; say "all done"
