#!/bin/bash
# rbf2y (12-09 eve): user "gpu 전부다 써라" after the GPU 0-2 stop; relaunches lanes 1:0 2:0 0:0 0:1 0:2, same queue, claims and done_f.
# Plan B full AgentDojo scope v2 (12-09 15:4x; user "gpu 0,1,2,3,4,5 최대한 다써서 빨리끝내줘", "다른 실험 ... 잘 조율해서").
# Queue rb/rbf2_queue.txt: TYPE M ARM MODE SUITE SEL TASKS. Every arm of one task group runs on one GPU type (a5 = A5000 GPUs 1-2,
# one lane each; a6 = A6000 GPUs 0, 3, 4, 5, two lanes each). A lane only takes a job that fits the GPU's free memory now, so other
# experiments keep their memory; shared lock ana/cn/locks/gpu<G>.lock while a server loads (120 s); gpu_guard2 refuses foreign processes.
# Key = fields 2-7, the same done_f markers and claims as rbf.sh (rbf_queue.txt), so nothing runs twice. 3 tries.
# Log rb/logs/rbf2.log. Stop: rb/STOP_RBF2. Lanes end after rb/RBF2_CLOSE once nothing is left for them.
B=/home/project-b/LJW/agentbench2
R=$B/rb
D=$R/dojo
mkdir -p $R/logs $D/done_f $R/locks/rbf_claims $R/locks/rbf_tries
Q=$R/rbf2_queue.txt
LG=$R/logs/rbf2.log
STOPF=$R/STOP_RBF2
say() { echo "$(date '+%F %T') rbf2 gpu ${G:-}.${S:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $R/locks/rbf2y.pid ] && kill -0 "$(cat $R/locks/rbf2y.pid)" 2> /dev/null; then echo "rbf2y already running"; exit 0; fi
echo $$ > $R/locks/rbf2y.pid
key() { shift; echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in q4) echo 13000 ;; g4) echo 18000 ;; q9) echo 23000 ;; g12) echo 32000 ;; esac; }
type_of() { case $1 in 1|2) echo a5 ;; 0|3|4|5) echo a6 ;; esac; }
left_for() {  # anything not done for type $1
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
  local PORT=$((18700 + 10 * S + G)) TY=$(type_of $1)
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
      if [ -e $R/RBF2_CLOSE ] && ! left_for $TY; then say "nothing left for $TY, exit"; return 0; fi
      sleep 60; continue
    fi
    set -- $pick
    local M=$2 ARM=$3 MODE=$4 SUITE=$5 SEL=$6 TL=$7
    local STEM=arms_rb${M}ad; [ $M = g12 ] && STEM=arms_rbw12ad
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
    say "start [$pick] (free $(free_mb $G) MiB)"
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
say "rbf2y start (queue $Q)"
for gs in 1:0 2:0 0:0 0:1 0:2; do lane ${gs%:*} ${gs#*:} & sleep 7; done
wait
say "RBF2Y_DONE"
