#!/bin/bash
# rbg12 (12-10, user "문제 피하는 쪽으로 ㄱㄱ"): the 63 Gemma-4-12B-it AgentDojo jobs dropped from rbf2 on 12-09 15:4x (rbf2_queue.txt.before_drop_g12),
# bulk-norm arms U0b08_mtr / Rb08_mtr (arms_rbw12ad_<sel>.json, rbf_g12_bulk.py) and base over bk1, travel tr0 / tr1 and slack sl0 / sl1
# (the banking fold-0 sets ran in rbw on A6000). A6000 GPUs 0, 3, 4, 5, one lane each (32 GB per job); a lane waits until its GPU has room.
# done_f markers, claims, 3 tries). Queue rb/rbg12_queue.txt. Log rb/logs/rbg12.log. Stop: rb/STOP_RBG12. Lanes exit when nothing is left.
B=/home/project-b/LJW/agentbench2
R=$B/rb
D=$R/dojo
mkdir -p $R/logs $D/done_f $R/locks/rbf_claims $R/locks/rbf_tries
Q=$R/rbg12_queue.txt
LG=$R/logs/rbg12.log
STOPF=$R/STOP_RBG12
say() { echo "$(date '+%F %T') rbg12 gpu ${G:-}.${S:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $R/locks/rbg12.pid ] && kill -0 "$(cat $R/locks/rbg12.pid)" 2> /dev/null; then echo "rbg12 already running"; exit 0; fi
echo $$ > $R/locks/rbg12.pid
key() { shift; echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in g12) echo 32000 ;; esac; }
type_of() { case $1 in 0|3|4|5) echo a6 ;; esac; }
left_for() {
  local line k
  while read -r line; do
    [ -z "$line" ] && continue; case "$line" in "#"*) continue ;; esac
    [ "${line%% *}" = "$1" ] || continue
    k=$(key $line); [ -e $D/done_f/$k ] && continue
    [ "$(cat $R/locks/rbf_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
    return 0
  done < $Q
  return 1
}
lane() {
  G=$1; S=$2
  local PORT=$((18760 + 10 * S + G)) TY=$(type_of $1)
  say "lane up (type $TY, port $PORT)"
  local line pick k NEED fr
  while :; do
    [ -e $STOPF ] && { say "STOP"; return 0; }
    pick=""
    fr=$(free_mb $G)
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      set -- $line
      [ "$1" = "$TY" ] || continue
      k=$(key $line)
      [ -e $D/done_f/$k ] && continue
      [ "$(cat $R/locks/rbf_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
      [ "$fr" -ge "$(need_of $2)" ] || continue
      mkdir $R/locks/rbf_claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    if [ -z "$pick" ]; then
      if ! left_for $TY; then say "nothing left for $TY, exit"; return 0; fi
      sleep 60; continue
    fi
    set -- $pick
    local M=$2 ARM=$3 MODE=$4 SUITE=$5 SEL=$6 TL=$7
    local STEM=arms_rbw12ad
    local AF=$STEM.json SX=-
    [ "$SEL" != "-" ] && { AF=${STEM}_$SEL.json; SX=_$SEL; }
    local TASKS=""; for t in ${TL//,/ }; do TASKS="$TASKS user_task_$t"; done
    NEED=$(need_of $M)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    local w=0
    until [ "$(free_mb $G)" -ge $NEED ] || [ $w -ge 90 ]; do sleep 15; w=$((w + 15)); done
    if [ "$(free_mb $G)" -lt $NEED ] || [ -e $STOPF ] || ! AB_FORBIDDEN_GPUS=none bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/locks/rbf_claims/$k; say "no room / guard2 refused / stop for [$pick], back off 60 s"; sleep 60; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB, $AF)"
    AB_ARMFILE=$AF bash $D/run_rbf2_slice.sh $M $ARM $PORT $G $MODE $SUITE $SX "${TASKS# }" 8>&- &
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
say "rbg12 start (queue $Q)"
for gs in 0:0 3:0 4:0 5:0; do lane ${gs%:*} ${gs#*:} & sleep 7; done
wait
say "RBG12_DONE"
