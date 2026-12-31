#!/bin/bash
. /home/project-b/LJW/uni/vecbase/srv/vb_lane.sh lib $1
JOBS="q9:1 q9:0 q9:2 g4:1 g4:0 g4:2"; ROWS="60 36 24 12 8 4"
if [ "$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $G | tr -d ' ')" -lt 40000 ]; then
  JOBS="g4:0 g4:1 g4:2"; ROWS="36 24 12 8 4"; VB_FREE=23000
fi
while true; do
  { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_am2 ]; } && exit
  left=0; for j in $JOBS; do [ -d $Z/claim/am2_${j/:/_} ] || left=1; done
  [ $left = 1 ] || exit 0
  gpu_idle || { sleep 20; continue; }
  sleep 8; gpu_idle || continue
  for j in $JOBS; do
    m=${j%:*}; f=${j#*:}; ID=am2_${m}_$f; T=vbam_${m}_unit_x2_f$f
    mkdir $Z/claim/$ID 2> /dev/null || continue
    t0=$(date +%s); say "claim $ID"
    ( am_env $m; cd $S/ab/r1203/ana
      for RB in $ROWS; do
        [ -f $AB_NE/steer_am/${T}_DONE ] && break
        AB_STEER_ROWS=$RB $PY -u $Z/srv/vb_am.py amwin $T >> $Z/logs/am_$T.log 2>&1
        [ -f $AB_NE/steer_am/${T}_DONE ] && break
        tail -60 $Z/logs/am_$T.log | grep -qi "out of memory" || exit 3
        say "$ID: out of memory at $RB rows"
      done
      [ -f $AB_NE/steer_am/${T}_DONE ] )
    rc=$?; say "$ID rc=$rc $((($(date +%s) - t0) / 60)) min"
    [ $rc = 0 ] && touch $Z/done/$ID
    break
  done
done
