#!/bin/bash
# UNI AD lane (supervisor uni_ad<GPU>): claims AgentDojo jobs from $S/queue_ad.txt only when every PB job is claimed and GPU $1 has
# >= 18 GB free; runs ab/rb/dojo/run_uni_slice.sh (HF steering server + agentdojo v1.2.2 client). Done = $S/done/ID. Stop: $S/STOP.
G=$1; S=/workspace/uni; D=$S/ab/rb/dojo; LG=$S/logs/lane_ad_g$G.log; PORT=$((18400 + G))
mkdir -p $S/claim $S/done
say() { echo "$(date '+%F %T') ad g$G $*" >> $LG; }
pb_unclaimed() { local n=0; while read -r ID rest; do [ -z "$ID" ] || [ "${ID:0:1}" = "#" ] && continue; [ -d $S/claim/$ID ] || n=$((n + 1)); done < $S/queue_pb.txt; echo $n; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
say "lane start pid $$"
while true; do
  [ -e $S/STOP ] && { say "STOP"; exit 0; }
  if [ "$(pb_unclaimed)" != 0 ] || [ "$(free_mb)" -lt 18000 ]; then sleep 300; continue; fi
  job=""
  while read -r ID M ARM SX MODE SUITE TASKS AF; do
    [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue
    mkdir $S/claim/$ID 2> /dev/null || continue
    job="$ID"; break
  done < $S/queue_ad.txt
  [ -z "$job" ] && { say "AD queue empty"; sleep 900; continue; }
  say "claim $ID $M $ARM $SX $MODE $SUITE"
  cd $D
  AB_ARMFILE=$AF bash $D/run_uni_slice.sh $M $ARM $PORT $G $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1
  rc=$?
  say "$ID rc=$rc"
  [ $rc = 0 ] && touch $S/done/$ID || { rmdir $S/claim/$ID 2> /dev/null; sleep 120; }
done
