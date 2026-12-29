#!/bin/bash
# UNI AD+AM lane v3 (supervisor uni_x3_g<GPU>s<SLOT>, from 2026-12-19 22:xx KST): two slots per GPU on queue_x.txt.
# Role file $S/gpus_x3. Slot 0 takes any job; slot 1 takes only Q4 AD jobs (HF server about 9 GB on the 2080 Ti).
# State files $S/lanestate/g<G>s<SLOT> = idle | small | big. A big job (Q9 AD, AM) starts only on slot 0, only while slot 1 is idle
# and >= 20000 MiB is free; a small job needs >= 10000 MiB free and the other slot not big. The claim decision runs under a
# per-GPU flock that is held until this slot's own server answers on its port (max 600 s) plus 30 s, so the next slot sees the
# new server's memory. Ports 18420 + G + 10*SLOT never overlap the v2 lanes (18400 + G); a slot does not claim while its port is in use. Done = $S/done/ID; a failed
# job releases its claim. Jobs claimed for delta have a claim dir too, so they are skipped here. Stop: touch $S/STOP.
# 12-19 23:5x KST: AM q4 branch added (UNI Q4 AM cell, AB_NE neq4).
# 12-20 14:4x KST: (1) the lane also works while the PB lane of its GPU reports "queue empty" as its last log line, so a GPU goes on with
# queue_x as soon as the PB queue is used up; (2) AM jobs hold all seeds of an arm, rows/batch 16 8 4 (q4) or 12 6 4 3 (q9, g4) on OOM,
# starting from the last size that worked for the model (lanestate/am_rb_<M>); (3) a job that failed 3 times (fail/ID) is skipped.
G=$1; SL=$2; S=/workspace/uni; D=$S/ab/rb/dojo; AMA=$S/ab/r1203/ana; LG=$S/logs/lane_x3_g${G}s$SL.log; PORT=$((18420 + G + 10 * SL))
mkdir -p $S/claim $S/done $S/lanestate $S/fail
ST=$S/lanestate/g${G}s$SL; OT=$S/lanestate/g${G}s$((1 - SL))
echo idle > $ST
exec 9> $S/lanestate/g$G.lock
say() { echo "$(date '+%F %T') x3 g${G}s$SL $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
role_on() { grep -qw $G $S/gpus_x3 2> /dev/null || tail -n 1 $S/logs/lane_g$G.log 2> /dev/null | grep -q "queue empty"; }
size_of() { if [ "$1" = AD ] && [ "$2" = q4 ]; then echo small; else echo big; fi; }
pick() {
  local free other T ID REST M sz
  free=$(free_mb); other=$(cat $OT 2> /dev/null || echo idle)
  while read -r T ID REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue; [ -d $S/claim/$ID ] && continue
    [ "$(cat $S/fail/$ID 2> /dev/null | wc -l)" -ge 3 ] && continue
    M=${REST%% *}; sz=$(size_of $T $M)
    if [ $sz = small ]; then
      [ $SL = 1 ] && [ "$other" = big ] && continue
      [ "$free" -lt 10000 ] && continue
    else
      [ $SL = 1 ] && continue
      [ "$other" != idle ] && continue
      [ "$free" -lt 20000 ] && continue
    fi
    mkdir $S/claim/$ID 2> /dev/null || continue
    echo $sz > $ST
    echo "$T $ID $REST"; return 0
  done < $S/queue_x.txt
  return 1
}
run_am() {  # ID M TAG ARM OFF NS
  local ID=$1 M=$2 TAG=$3 ARM=$4 OFF=$5 NS=$6 RB RBS RB0
  ( . $S/.venv/bin/activate
    export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
    export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080 AB_EXTRA_GPUS=$G AB_ALLOW_SHARED=1
    case $M in
      q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_NE=$AMA/neq4; unset AB_NL ;;
      q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_NE=$AMA/neq9; unset AB_NL ;;
      g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_NE=$AMA/neg4 ;;
    esac
    export AB_ARMS=$ARM AB_SEED_OFF=$OFF AB_SEEDS=$NS AB_ROWS_SUFFIX=_${ARM}_s$OFF
    cd $AMA
    case $M in q4) RBS="16 8 4" ;; *) RBS="12 6 4 3" ;; esac
    RB0=$(cat $S/lanestate/am_rb_$M 2> /dev/null); RB0=${RB0:-99}
    for RB in $RBS; do
      [ $RB -gt $RB0 ] && continue
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      echo "$(date '+%F %T') x3 g${G}s$SL $ID amwin rows/batch $RB" >> $LG
      AB_STEER_ROWS=$RB python -u ab_ne.py amwin $TAG >> $S/logs/am_${ID}.log 2>&1
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && { echo $RB > $S/lanestate/am_rb_$M; exit 0; }
      tail -60 $S/logs/am_${ID}.log | grep -qi "out of memory" || exit 3
    done
    exit 4 )
}
run_line() {
  set -- $1
  if [ "$1" = AD ]; then
    shift; local ID=$1 M=$2 ARM=$3 SX=$4 MODE=$5 SUITE=$6 TASKS=$7 AF=$8
    cd $D && AB_ARMFILE=$AF bash $D/run_uni_slice.sh $M $ARM $PORT $G $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1
  else
    shift; run_am "$@"
  fi
}
say "lane x3 start pid $$ port $PORT (role file gpus_x3: $(cat $S/gpus_x3 2> /dev/null))"
while true; do
  [ -e $S/STOP ] && { echo idle > $ST; say "STOP"; exit 0; }
  if ! role_on; then echo idle > $ST; sleep 300; continue; fi
  if ss -ltn 2> /dev/null | grep -q ":$PORT "; then say "port $PORT in use, not claiming"; sleep 300; continue; fi
  flock 9
  line=$(pick)
  if [ -z "$line" ]; then flock -u 9; echo idle > $ST; sleep 600; continue; fi
  set -- $line; ID=$2
  say "claim $line"
  run_line "$line" 9>&- &
  JP=$!
  for i in $(seq 1 60); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $JP 2> /dev/null || break; sleep 10; done
  sleep 30
  flock -u 9
  wait $JP; rc=$?
  say "$ID rc=$rc"
  echo idle > $ST
  [ $rc = 0 ] && touch $S/done/$ID || { echo "$(date '+%F %T') g${G}s$SL rc=$rc" >> $S/fail/$ID; rmdir $S/claim/$ID 2> /dev/null; sleep 120; }
done
