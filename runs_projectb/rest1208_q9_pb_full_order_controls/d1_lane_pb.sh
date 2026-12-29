#!/bin/bash
# rest1208 17:3x: D1 = AM order control (ab_ne.py amwin ordam: viow8 at d 0.1, three pool draws pr8a-c; vio8 = T9e rows, not rerun; T9e prompts,
# window 128-640) on project-b GPUs 1 and 2 (user 17:3x: "gpu2도 써도될듯"), all 12 seed blocks 5000-5044 of 4 seeds; a GPU claims a block with
# mkdir rest1208/d1claim/<off>; 13319 runs no D1. Code rest1208/d1ana (ab_core allows GPUs 1, 2). Rows ana/ne/steer_am/rows_ordam_pb<G>_<off>.jsonl.
# usage: bash d1_lane_pb.sh GPU. Stop: touch rest1208/STOP_D1PB.
B=/home/project-b/LJW/agentbench2; A=$B/ana; HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
source $B/ops/env_ab.sh
G=$1; LG=$B/rest1208/d1_lane_pb.log
say() { echo "$(date "+%F %T") g$G $*" >> $LG; }
FORB=$(for x in 0 1 2 3 4 5; do [ $x != $G ] && echo $x; done | paste -sd,)
cd $A
exec 9> cn/locks/gpu$G.lock
flock -w 3600 9 || { say "gpu$G lock not free after 1 h"; exit 3; }
AB_FORBIDDEN_GPUS=$FORB bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }
mkdir -p $B/rest1208/d1claim
say "lane start pid $$"
for OFF in $(seq 5000 4 5044); do
  [ -f $B/rest1208/STOP_D1PB ] && { say STOP_D1PB; exit 0; }
  mkdir $B/rest1208/d1claim/$OFF 2> /dev/null || continue
  say "D1 seeds $OFF+4 start"
  CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=projectb AB_FORBIDDEN_GPUS=$FORB AB_ARMS=viow8_d0.1,pr8a_d0.1,pr8b_d0.1,pr8c_d0.1 AB_SEED_OFF=$OFF AB_SEEDS=4 \
    AB_ROWS_SUFFIX=_pb${G}_$OFF AB_STEER_ROWS=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    $HPY -u $B/rest1208/d1ana/ab_ne.py amwin ordam >> $B/rest1208/amwin_ordam_pb$G.log 2>&1
  RC=$?
  say "D1 seeds $OFF+4 rc=$RC"
  if [ $RC = 0 ]; then touch $B/rest1208/d1claim/$OFF/done; else rmdir $B/rest1208/d1claim/$OFF; say "released $OFF"; exit 5; fi
done
say "no D1 jobs left"
