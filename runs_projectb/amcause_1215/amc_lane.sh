#!/bin/bash
B=/home/project-b/LJW/agentbench2
R=$B/amcause_1215
Q=$R/queue.txt
mkdir -p $R/logs $R/done $R/tries
rm -rf $R/claims; mkdir -p $R/claims
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$R/logs/lanes.log
say() { echo "$(date '+%F %T') amc gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
key() { echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in top) echo 12000 ;; q4) echo 22500 ;; am) [ $2 = q9 ] && echo 23300 || echo 21000 ;; esac; }
fits() { set -- $2; case $1 in q4) [ $G = 2 ] ;; top) [ -e $R/out/cands_$2.json ] ;; *) true ;; esac; }
runjob() {
  set -- $1
  case $1 in
    top)
      (source $B/ops/env_ab.sh; export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 PYTHONDONTWRITEBYTECODE=1 \
        PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
       cd $B/cn2/ana && exec $PYX -u $R/code/amtop.py $2 >> $R/logs/top_$2.log 2>&1) ;;
    am) bash $B/cn2/ana/cn2_job.sh $G 0 am $2 $3 $4 $5 $6 ;;
    q4)
      local TAG=$2 ARMS=$3 SO=$4 NS=$5 RB RC LOGF=$R/logs/amwin_$2_$3_s$4.log
      for RB in 12 8 4; do
        (cd $B/ana && source $B/ops/env_ab.sh && export AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID \
          PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=$G AB_ROWS_SUFFIX=_s${SO}_${ARMS//,/_} AB_STEER_ROWS=$RB AB_ARMS=$ARMS AB_SEED_OFF=$SO \
          AB_SEEDS=$NS && exec $PYX -u ab_ne.py amwin $TAG >> $LOGF 2>&1)
        RC=$?
        [ $RC = 0 ] && return 0
        tail -n 80 $LOGF | grep -qi "out of memory" || return $RC
        echo "$(date '+%F %T') out of memory at $RB rows per batch" >> $LOGF
      done
      return 9 ;;
  esac
}
lane() {
  G=$1; say "lane up"
  local line pick k NEED
  while :; do
    [ -e $R/STOP ] && { say STOP; return 0; }
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      k=$(key $line)
      [ -e $R/done/$k ] && continue
      [ "$(cat $R/tries/$k 2> /dev/null || echo 0)" -ge 2 ] && continue
      fits $G "$line" || continue
      mkdir $R/claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    [ -z "$pick" ] && { say "nothing left for this GPU, exit"; return 0; }
    NEED=$(need_of $pick)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $R/STOP ] && break; sleep 20; done
    if [ -e $R/STOP ] || ! AB_FORBIDDEN_GPUS=0,3,4,5 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/claims/$k; say "guard2 refused or stop [$pick], wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    runjob "$pick"; local rc=$?
    flock -u 8; exec 8>&-
    if [ $rc = 0 ]; then touch $R/done/$k; say "done [$pick]"
    else echo $(( $(cat $R/tries/$k 2> /dev/null || echo 0) + 1 )) > $R/tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $R/claims/$k 2> /dev/null
  done
}
if [ -e $R/amc.pid ] && kill -0 "$(cat $R/amc.pid)" 2> /dev/null; then echo "amc already running"; exit 0; fi
echo $$ > $R/amc.pid
say "amc start"
for g in 1 2; do lane $g & sleep 5; done
wait
n=$(ls $R/done | wc -l); t=$(grep -cv '^#' $Q)
say "lanes ended: $n of $t jobs done"
[ "$n" = "$t" ] && { touch $R/AMC_DONE; say AMC_DONE; }
