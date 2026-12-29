#!/bin/bash
# UNI AD focused sets on the 1x A6000 box: slot $1 (0..n), port 18420+slot, GPU 0. $2 = models this slot may take (e.g. q9,q4). Stop: touch /workspace/uni/STOP.
N=$1; MS=$2; S=/workspace/uni; LG=$S/logs/lane_foc_$N.log; mkdir -p $S/claim $S/done $S/fail $S/lanestate; echo $$ > $S/lanestate/foc_$N.pid
say() { echo "$(date '+%F %T') slot$N $*" >> $LG; }
pick() {
  local T ID M REST
  while read -r T ID M REST; do
    [ "$T" = AD ] || continue; case ",$MS," in *,$M,*) ;; *) continue ;; esac
    [ -f $S/MODEL_$M ] || continue; [ -e $S/done/$ID ] && continue; [ "$(cat $S/fail/$ID 2>/dev/null | wc -l)" -ge 3 ] && continue
    mkdir $S/claim/$ID 2>/dev/null || continue; echo "$T $ID $M $REST"; return 0
  done < $S/queue_foc.txt
  return 1
}
say "lane start pid $$ models $MS"
while [ ! -e $S/STOP ]; do
  J=$(pick) || { sleep 30; continue; }
  read -r T ID M ARM SX MODE SUITE TASKS AF <<< "$J"; say "claim $ID"; T0=$(date +%s)
  AB_ARMFILE=$AF bash $S/ab/rb/dojo/run_uni_slice.sh $M $ARM $((18420 + N)) 0 $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1; RC=$?
  say "$ID rc=$RC $(( ($(date +%s) - T0) / 60 )) min"
  if [ $RC = 0 ]; then touch $S/done/$ID; else echo "$(date '+%F %T') rc=$RC" >> $S/fail/$ID; fi
  rmdir $S/claim/$ID
done
say "stopped"
