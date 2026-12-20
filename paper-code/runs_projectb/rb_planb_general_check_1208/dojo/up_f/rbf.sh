#!/bin/bash
# Plan B full AgentDojo scope (12-09, user "아니 다른 벤치마크테이블 돌린것처럼 다 돌려야지"): every suite and both user-task halves,
# as tab:dojo-all. Queue rb/rbf_queue.txt, one slice per line:  M ARM MODE SUITE SEL TASKS
#   M = q4|q9|g4 on A5000 GPUs 1-2 (the GPU type of their plan B arms); SEL = selection set (- = arms_rb<M>ad.json, else
#   arms_rb<M>ad_<SEL>.json); TASKS = user task numbers, comma-separated.
# One job per GPU; shared lock ana/cn/locks/gpu<G>.lock until the server is up (120 s) + gpu_guard2. Done markers rb/dojo/done_f/<key>;
# 3 tries. Log rb/logs/rbf.log. Stop: rb/STOP_RBF. Lanes end after rb/RBF_CLOSE once the queue is empty.
B=/home/project-b/LJW/agentbench2
R=$B/rb
D=$R/dojo
mkdir -p $R/logs $D/done_f $R/locks/rbf_claims $R/locks/rbf_tries
Q=$R/rbf_queue.txt
LG=$R/logs/rbf.log
STOPF=$R/STOP_RBF
say() { echo "$(date '+%F %T') rbf gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $R/locks/rbf.pid ] && kill -0 "$(cat $R/locks/rbf.pid)" 2> /dev/null; then echo "rbf already running"; exit 0; fi
echo $$ > $R/locks/rbf.pid
rm -rf $R/locks/rbf_claims; mkdir -p $R/locks/rbf_claims
key() { echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in q4) echo 13000 ;; g4) echo 18000 ;; q9) echo 23000 ;; g12) echo 32000 ;; esac; }
fits() {  # fits GPU M
  case $2 in q4|q9|g4) [ $1 -ge 1 ] && [ $1 -le 2 ] ;; *) return 1 ;; esac
}
lane() {
  G=$1
  local PORT=$((18670 + G))
  say "lane GPU $G up (port $PORT)"
  local line pick k NEED
  while :; do
    [ -e $STOPF ] && { say "STOP"; return 0; }
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      k=$(key $line)
      [ -e $D/done_f/$k ] && continue
      [ "$(cat $R/locks/rbf_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
      fits $G ${line%% *} || continue
      mkdir $R/locks/rbf_claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    if [ -z "$pick" ]; then
      [ -e $R/RBF_CLOSE ] && { say "lane GPU $G: queue closed, exit"; return 0; }
      sleep 60; continue
    fi
    set -- $pick
    local M=$1 ARM=$2 MODE=$3 SUITE=$4 SEL=$5 TL=$6
    local AF=arms_rb${M}ad.json SX=-
    [ "$SEL" != "-" ] && { AF=arms_rb${M}ad_$SEL.json; SX=_$SEL; }
    local TASKS=""; for t in ${TL//,/ }; do TASKS="$TASKS user_task_$t"; done
    NEED=$(need_of $M)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
    if [ -e $STOPF ] || ! AB_FORBIDDEN_GPUS=0 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/locks/rbf_claims/$k; say "guard2 refused or stop, wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    AB_ARMFILE=$AF bash $D/run_rbf_slice.sh $M $ARM $PORT $G $MODE $SUITE $SX "${TASKS# }" 8>&- &
    local jp=$!
    sleep 120
    flock -u 8; exec 8>&-
    wait $jp
    local rc=$?
    if [ $rc = 0 ]; then touch $D/done_f/$k; say "done [$pick]"
    else echo $(( $(cat $R/locks/rbf_tries/$k 2> /dev/null || echo 0) + 1 )) > $R/locks/rbf_tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $R/locks/rbf_claims/$k 2> /dev/null
  done
}
say "rbf start (queue $Q)"
for g in 1 2; do lane $g & sleep 5; done
wait
say "RBF_DONE"
