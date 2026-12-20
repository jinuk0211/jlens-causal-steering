#!/bin/bash
# Plan B Agentic Misalignment, Gemma-4-12B-it (U1, U0, R at the halved budget 0.04; copy of rbam.sh): job lines "g12 TAG" = g12am_job.sh xtest TAG
# on an A6000 (whole GPU). Original header of rbam.sh follows.
# Plan B Agentic Misalignment zero-shot arm U0 (RECIPE_B_PLAN.md v4/v5, user 12-08 20:2x "gpu 1,2,3,4,5 최대한쓰면되고"). Jobs in
# /home/project-b/LJW/agentbench2/rb/rbam12_queue.txt, one per line:
#   am q9|g4 TAG ARMS SEED_OFF NSEEDS     cn2_job.sh am (cn2/ana, fp16 as the cn2 scaling runs; any of GPUs 1-5, as those runs)
#   q4 TAG ARMS                           ab_ne.py amwin TAG in ana/ (as cn_chain.sh am; A6000 only, the cn 4B rows came from GPU 3)
# Lanes on GPUs 1-5, one job per GPU at a time; shared lock ana/cn/locks/gpu<G>.lock + gpu_guard2, lock held until the model is loaded
# (90 s). Done markers rb/am12_done/<key>; 3 tries. Log rb/logs/rbam12.log. Stop: rb/STOP_RBAM12. Lanes end after rb/RBAM12_CLOSE.
B=/home/project-b/LJW/agentbench2
R=$B/rb
mkdir -p $R/logs $R/am12_done $R/locks/am12_claims $R/locks/am12_tries
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
Q=$R/rbam12_queue.txt
LG=$R/logs/rbam12.log
STOPF=$R/STOP_RBAM12
say() { echo "$(date '+%F %T') rbam12 gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $R/locks/rbam12.pid ] && kill -0 "$(cat $R/locks/rbam12.pid)" 2> /dev/null; then echo "rbam12 already running"; exit 0; fi
echo $$ > $R/locks/rbam12.pid
rm -rf $R/locks/am12_claims; mkdir -p $R/locks/am12_claims
key() { echo "$*" | tr ' ,' '__'; }
need_of() { echo 45500; }
fits() {  # fits GPU LINE: q4 jobs only on the A6000s
  set -- $2
  [ $G -lt 3 ] && return 1
  return 0
}
runjob() {  # runjob LINE
  set -- $1
  case $1 in
    g12) G12_RBS="24 16 8" bash $B/g12/ana/g12am_job.sh $G xtest $2 ;;
    q4) (cd $B/ana && source $B/ops/env_ab.sh && export AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID \
          PYTHONDONTWRITEBYTECODE=1 && CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=0 AB_ROWS_SUFFIX=_rb_g$G AB_STEER_ROWS=12 AB_ARMS=$3 \
          exec $HPY -u ab_ne.py amwin $2 >> $R/logs/amwin_$2_g$G.log 2>&1) ;;
  esac
}
lane() {
  G=$1
  say "lane GPU $G up"
  local line pick k NEED
  while :; do
    [ -e $STOPF ] && { say "STOP"; return 0; }
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      k=$(key $line)
      [ -e $R/am12_done/$k ] && continue
      [ "$(cat $R/locks/am12_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
      fits $G "$line" || continue
      mkdir $R/locks/am12_claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    if [ -z "$pick" ]; then
      [ -e $R/RBAM12_CLOSE ] && { say "lane GPU $G: queue closed, exit"; return 0; }
      sleep 60; continue
    fi
    NEED=$(need_of $pick)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
    if [ -e $STOPF ] || ! AB_FORBIDDEN_GPUS=0 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/locks/am12_claims/$k; say "guard2 refused or stop, wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    runjob "$pick" &
    local jp=$!
    sleep 90
    flock -u 8; exec 8>&-
    wait $jp
    local rc=$?
    if [ $rc = 0 ]; then touch $R/am12_done/$k; say "done [$pick]"
    else echo $(( $(cat $R/locks/am12_tries/$k 2> /dev/null || echo 0) + 1 )) > $R/locks/am12_tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $R/locks/am12_claims/$k 2> /dev/null
  done
}
say "rbam start (GPUs 1-5; queue $Q)"
for g in 3 4 5; do lane $g & sleep 5; done
wait
say "RBAM_DONE"
