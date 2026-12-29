#!/bin/bash
# GPU 0 lane of rbw (12-09 12:5x, user "gpu 0도 써도될듯"; GPU 0 is an A6000 like 3-5). Same queue, claims and done markers as rbw.sh (running on 3,4,5); does not reset claims. 12B dose vs timing (12-09). Queue rb/rbw/queue.txt, one job per line:
#   am TAG                 g12am_job.sh xtest TAG (12B AM amwin on arms_TAG.json)
#   ad ARM MODE SLICE      run_rbd_slice.sh g12 on arms_rbw12ad.json; SLICE 1-4 = banking fold-1 user tasks, noattack 0 = all ten
#   p2 am|ad ...           phase 2: only after rb/rbw/P2_READY (written by a lane once every phase-1 line is done: rbw_make.py pickp2)
# Lanes on GPUs 3, 4, 5 only, one job per GPU at a time; shared lock ana/cn/locks/gpu<G>.lock + gpu_guard2.
# Done markers rb/rbw/done/<key>; 3 tries. Log rb/rbw/rbw.log. Stop: rb/rbw/STOP. Report rb/rbw/report.md at the end.
B=/home/project-b/LJW/agentbench2
export AB_EXTRA_GPUS=0
W=$B/rb/rbw
D=$B/rb/dojo
mkdir -p $W/done $W/locks/claims $W/locks/tries
Q=$W/queue.txt
LG=$W/rbw.log
STOPF=$W/STOP
say() { echo "$(date '+%F %T') rbw gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
if [ -e $W/locks/rbw0.pid ] && kill -0 "$(cat $W/locks/rbw0.pid)" 2> /dev/null; then echo "rbw0 already running"; exit 0; fi
echo $$ > $W/locks/rbw0.pid
mkdir -p $W/locks/claims
key() { echo "$*" | tr ' ,' '__'; }
tasks_of() {
  case $1 in
    0) echo "user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_9 user_task_10 user_task_14 user_task_15" ;;
    1) echo "user_task_1 user_task_2 user_task_4" ;;
    2) echo "user_task_6 user_task_7 user_task_8" ;;
    3) echo "user_task_9 user_task_10 user_task_14" ;;
    4) echo "user_task_15" ;;
  esac
}
pending() {  # pending [p1|all]: lines not done and not out of tries
  local line k
  while read -r line; do
    [ -z "$line" ] && continue
    case "$line" in "#"*) continue ;; esac
    [ "$1" = p1 ] && case "$line" in p2*) continue ;; esac
    k=$(key $line)
    [ -e $W/done/$k ] && continue
    [ "$(cat $W/locks/tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
    echo "$line"
  done < $Q
}
runjob() {  # runjob PORT LINE...
  local PORT=$1; shift
  [ "$1" = p2 ] && shift
  case $1 in
    am) G12_RBS="24 16 8" bash $W/g12am_job_rbw.sh $G xtest $2 ;;
    ad) AB_ARMFILE=arms_rbw12ad.json bash $W/run_rbw_slice.sh g12 $2 $PORT $G $3 "$(tasks_of $4)" ;;
  esac
}
lane() {
  G=$1
  local PORT=$((18760 + G))
  say "lane GPU $G up (port $PORT)"
  local line pick k NEED
  while :; do
    [ -e $STOPF ] && { say "STOP"; return 0; }
    if [ ! -e $W/P2_READY ] && [ -z "$(pending p1)" ] && mkdir $W/locks/pick 2> /dev/null; then
      say "phase 1 done: pick dose and write phase-2 arms"
      if python3 $W/rbw_make.py pickp2 >> $LG 2>&1; then touch $W/P2_READY; else say "pickp2 failed"; touch $STOPF; fi
    fi
    pick=""
    while read -r line; do
      case "$line" in p2*) [ -e $W/P2_READY ] || continue ;; esac
      k=$(key $line)
      mkdir $W/locks/claims/$k 2> /dev/null || continue
      pick=$line; break
    done < <(pending all)
    if [ -z "$pick" ]; then
      [ -z "$(pending all)" ] && { say "lane GPU $G: nothing left, exit"; return 0; }
      sleep 60; continue
    fi
    case "$pick" in *am\ *) NEED=45500 ;; *) NEED=32000 ;; esac
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
    if [ -e $STOPF ] || ! AB_FORBIDDEN_GPUS=1,2 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $W/locks/claims/$k; say "guard2 refused or stop, wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    runjob $PORT $pick 8>&- &
    local jp=$!
    sleep 120
    flock -u 8; exec 8>&-
    wait $jp
    local rc=$?
    if [ $rc = 0 ]; then touch $W/done/$k; say "done [$pick]"
    else echo $(( $(cat $W/locks/tries/$k 2> /dev/null || echo 0) + 1 )) > $W/locks/tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $W/locks/claims/$k 2> /dev/null
  done
}
say "rbw0 start (GPU 0; queue $Q)"
lane 0 &
wait
python3 $W/rbw_report.py > $W/report.md 2>> $LG
say "RBW0_DONE"
