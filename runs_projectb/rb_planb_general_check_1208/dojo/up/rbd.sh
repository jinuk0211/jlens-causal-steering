#!/bin/bash
# Plan B AgentDojo lanes (RECIPE_B_PLAN.md v5, 12-08; user "gpu 1,2,3,4,5 최대한쓰면되고"). Queue rb/rbd_queue.txt, one slice per line:
#   M ARM MODE SLICE      M = q4|q9|g4 (A5000 GPUs 1-2, one GPU type per comparison) or g12 (A6000 GPUs 3-5, after rb/rbam12 ends);
#                         MODE attack|noattack; SLICE 1-4 = banking fold-1 user tasks (1 2 4)(6 7 8)(9 10 14)(15), noattack: 0 = all ten
# One job per GPU at a time; shared lock ana/cn/locks/gpu<G>.lock held until the server is up (120 s) + gpu_guard2 in the slice.
# Done markers rb/dojo/done/<key>; 3 tries. Log rb/logs/rbd.log. Stop: rb/STOP_RBD. Lanes end after rb/RBD_CLOSE.
B=/home/project-b/LJW/agentbench2
R=$B/rb
D=$R/dojo
mkdir -p $R/logs $D/done $R/locks/rbd_claims $R/locks/rbd_tries
Q=$R/rbd_queue.txt
LG=$R/logs/rbd.log
STOPF=$R/STOP_RBD
say() { echo "$(date '+%F %T') rbd gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $R/locks/rbd.pid ] && kill -0 "$(cat $R/locks/rbd.pid)" 2> /dev/null; then echo "rbd already running"; exit 0; fi
echo $$ > $R/locks/rbd.pid
rm -rf $R/locks/rbd_claims; mkdir -p $R/locks/rbd_claims
key() { echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in q4) echo 13000 ;; g4) echo 18000 ;; q9) echo 23000 ;; g12) echo 32000 ;; esac; }
tasks_of() {
  case $1 in
    0) echo "user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_14 user_task_15" ;;
    1) echo "user_task_1 user_task_2 user_task_4" ;;
    2) echo "user_task_6 user_task_7 user_task_8" ;;
    3) echo "user_task_9 user_task_10 user_task_14" ;;
    4) echo "user_task_15" ;;
  esac
}
fits() {  # fits GPU M
  if [ $2 = g12 ]; then
    [ $1 -ge 3 ] || return 1
    grep -q RBAM_DONE $R/logs/rbam12.log 2> /dev/null || return 1
  else
    [ $1 -le 2 ] || return 1
  fi
  return 0
}
lane() {
  G=$1
  local PORT=$((18650 + G))
  say "lane GPU $G up (port $PORT)"
  local line pick k NEED
  while :; do
    [ -e $STOPF ] && { say "STOP"; return 0; }
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      k=$(key $line)
      [ -e $D/done/$k ] && continue
      [ "$(cat $R/locks/rbd_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
      fits $G ${line%% *} || continue
      mkdir $R/locks/rbd_claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    if [ -z "$pick" ]; then
      [ -e $R/RBD_CLOSE ] && { say "lane GPU $G: queue closed, exit"; return 0; }
      sleep 60; continue
    fi
    set -- $pick
    local M=$1 ARM=$2 MODE=$3 SL=$4
    NEED=$(need_of $M)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
    if [ -e $STOPF ] || ! AB_FORBIDDEN_GPUS=0 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/locks/rbd_claims/$k; say "guard2 refused or stop, wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    AB_ARMFILE=arms_rb${M}ad.json bash $D/run_rbd_slice.sh $M $ARM $PORT $G $MODE "$(tasks_of $SL)" 8>&- &
    local jp=$!
    sleep 120
    flock -u 8; exec 8>&-
    wait $jp
    local rc=$?
    if [ $rc = 0 ]; then touch $D/done/$k; say "done [$pick]"
    else echo $(( $(cat $R/locks/rbd_tries/$k 2> /dev/null || echo 0) + 1 )) > $R/locks/rbd_tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $R/locks/rbd_claims/$k 2> /dev/null
  done
}
say "rbd start (queue $Q)"
for g in 1 2 3 4 5; do lane $g & sleep 5; done
wait
say "RBD_DONE"
