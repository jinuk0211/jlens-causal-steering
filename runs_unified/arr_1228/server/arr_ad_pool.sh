#!/bin/bash
# arr_1228: AgentDojo slices on one GPU, several servers at a time (single-stream HF servers). usage: arr_ad_pool.sh GPU WORKERS
# queue_ad.txt: ID M ARM GROUP ARMFILE TASKS(comma). Claims, done and fail as in the lane. A worker starts a slice only when enough memory is free.
[ "$2" = g12d ] && exec bash /home/project-b/LJW/uni/arr1228/srv/arr_g12d.sh $1  # E7 uses the same job type
G=$1; K=$2; S=/home/project-b/LJW/uni; Z=$S/arr1228; LG=$Z/logs/lane.log; Q=$Z/queue_ad.txt
say() { echo "$(date '+%F %T') g$G ad $*" >> $LG; }
need() { case $1 in q9) echo 22500 ;; g4) echo 19000 ;; q4) echo 12500 ;; esac; }
free() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
worker() {
  local w=$1 port=$((18700 + G * 10 + $1)) ID M ARM GRP AF T got t0 rc
  sleep $((w * 5))
  while true; do
    { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_g$G ]; } && return
    got=; exec 9> $Z/state/ad_start_g$G.lock; flock 9
    while read -r ID M ARM GRP AF T; do
      [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
      [ -e $Z/done/$ID ] && continue
      [ "$(cat $Z/fail/$ID 2> /dev/null | wc -l)" -ge 2 ] && continue
      [ -d $Z/claim/$ID ] && continue
      [ "$(free)" -ge "$(need $M)" ] || { got=wait; break; }
      mkdir $Z/claim/$ID 2> /dev/null || continue
      got=1; break
    done < $Q
    [ "$got" = 1 ] || { flock -u 9; [ "$got" = wait ] && { sleep 45; continue; }; return; }
    t0=$(date +%s); say "claim $ID (worker $w)"
    bash $Z/srv/arr_dojo_slice.sh $M $ARM $GRP $port $G "${T//,/ }" $AF 9>&- &
    local p=$!
    sleep 75; flock -u 9
    wait $p; rc=$?
    say "$ID rc=$rc $((($(date +%s) - t0) / 60)) min"
    [ $rc = 0 ] && touch $Z/done/$ID || { echo "$(date '+%F %T') rc=$rc" >> $Z/fail/$ID; rmdir $Z/claim/$ID 2> /dev/null; sleep 20; }
  done
}
for w in $(seq 1 $K); do worker $w & done
wait
say "pool done"
