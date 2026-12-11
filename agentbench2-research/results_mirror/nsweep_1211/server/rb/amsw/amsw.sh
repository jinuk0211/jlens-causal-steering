#!/bin/bash
# amsw (12-11, user: AM violation stems up + request stems down, N 8/64/256, Q4/Q9/E4B; "0,1,2,3,4,5 다쓰면돼"). Queue rb/amsw/queue.txt:
#   q4 ARMS SEED_OFF NSEEDS     ab_ne.py amwin amsw4 in ana/ (AB_PLATFORM=projectb as cnam/rbq4amb; A6000 only: GPUs 0,3,4,5)
#   am q9|g4 TAG ARMS SO NS     cn2_job.sh am (cn2/ana, fp16 as the cn9/cng4 runs; GPUs 1-5)
# One job per GPU; lock ana/cn/locks/gpu<G>.lock + gpu_guard2 (no foreign process). Done markers rb/amsw/done/<key>. Log rb/amsw/logs/lanes.log.
# Stop: touch rb/amsw/STOP.
B=/home/project-b/LJW/agentbench2
R=$B/rb/amsw
mkdir -p $R/logs $R/done $R/tries
rm -rf $R/claims; mkdir -p $R/claims
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$R/logs/lanes.log
say() { echo "$(date '+%F %T') amsw gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
key() { echo "$*" | tr ' ,' '__'; }
need_of() { case $1 in q4) echo 22500 ;; am) [ $2 = q9 ] && echo 23500 || echo 21000 ;; esac; }
fits() { set -- $2; case $1 in q4) [ $G = 0 ] || [ $G -ge 3 ] ;; am) [ $G -ge 1 ] ;; esac; }
runjob() {
  set -- $1
  case $1 in
    q4) (cd $B/ana && source $B/ops/env_ab.sh && export AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID \
          PYTHONDONTWRITEBYTECODE=1 && CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=1 AB_ROWS_SUFFIX=_s$3_${2//,/_} AB_STEER_ROWS=12 AB_ARMS=$2 \
          AB_SEED_OFF=$3 AB_SEEDS=$4 exec $HPY -u ab_ne.py amwin amsw4 >> $R/logs/amwin_amsw4_${2//,/_}_s$3.log 2>&1) ;;
    am) bash $B/cn2/ana/cn2_job.sh $G 0 am $2 $3 $4 $5 $6 ;;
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
    done < $R/queue.txt
    [ -z "$pick" ] && { say "nothing left for this GPU, exit"; return 0; }
    NEED=$(need_of $pick)
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $R/STOP ] && break; sleep 20; done
    if [ -e $R/STOP ] || ! AB_FORBIDDEN_GPUS=none bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/claims/$k; say "guard2 refused or stop [$pick], wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    runjob "$pick" &
    local jp=$!
    sleep 90; flock -u 8; exec 8>&-
    wait $jp; local rc=$?
    if [ $rc = 0 ]; then touch $R/done/$k; say "done [$pick]"
    else echo $(( $(cat $R/tries/$k 2> /dev/null || echo 0) + 1 )) > $R/tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $R/claims/$k 2> /dev/null
  done
}
if [ -e $R/amsw.pid ] && kill -0 "$(cat $R/amsw.pid)" 2> /dev/null; then echo "amsw already running"; exit 0; fi
echo $$ > $R/amsw.pid
say "amsw start"
for g in 0 1 2 3 4 5; do lane $g & sleep 5; done
wait
n=$(ls $R/done | wc -l); t=$(grep -cv '^#' $R/queue.txt)
say "lanes ended: $n of $t jobs done"
[ "$n" = "$t" ] && { touch $R/AMSW_DONE; say AMSW_DONE; }
