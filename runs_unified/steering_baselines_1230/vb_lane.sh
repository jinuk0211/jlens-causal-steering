#!/bin/bash
[ "$1" = lib ] && G=$2 || G=$1
S=/home/project-b/LJW/uni; Z=$S/vecbase; W=$S/wsplit; A=$S/ab/ana; LG=$Z/logs/lane.log; PORT=$((18760 + G)); QF=${VB_QUEUE:-$Z/queue_vb.txt}
PY=/home/project-b/LJW/ontoloop/.venv/bin/python
[[ "$G" =~ ^[0-5]$ ]] || { echo "usage: vb_lane.sh GPU"; exit 2; }
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
gpu_idle() {
  local uuid n f
  uuid=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $G | tr -d ' ')
  n=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | tr -d ' ' | grep -c "$uuid")
  f=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ')
  [ "$n" = 0 ] && [ "$f" -ge ${VB_FREE:-45000} ]
}
fn() { sed -n "/^$1() {/,/^}/p" $2; }
eval "$(fn stats_line $W/ws_delta_lane4.sh)"
eval "$(fn am_env $S/basecmp/srv/bc_lane.sh)"
eval "$(fn pb_env $S/arr1228/srv/arr_lane4.sh)"
am_ne() { case $1 in q4) echo $S/ab/r1203/ana/neq4 ;; q9) echo $S/ab/r1203/ana/neq9 ;; g4) echo $S/ab/r1203/ana/neg4 ;; esac; }
run_cap() {
  ( [ $2 = pb ] && pb_env $3
    am_env $3
    case $2 in pb) cd $A ;; ad) cd $S/ab/rb/dojo/ana_c ;; *) cd $S/ab/r1203/ana ;; esac
    B="vb_capture.py $2"; [ $2 = rd ] && B=vb_rd.py
    if [ ! -f $Z/cap/$2_$3.npz ]; then
      $PY -u $Z/srv/$B $3 >> $Z/logs/cap_$1.log 2>&1 && grep -q CAPTURE_DONE $Z/logs/cap_$1.log || exit 1
    fi
    [ $2 = rd ] && exit 0
    run_arms $1 $2 $3 vec 1 )
}
run_arms() {
  grep -qx "ARMS_DONE $2 $3 $4 $5" $Z/logs/arms_$2_$3.log 2> /dev/null && return 0
  VB_GROUP=$4 VB_SIZE=$5 CUDA_VISIBLE_DEVICES= $PY -u $Z/srv/vb_arms.py $2 $3 >> $Z/logs/arms_$2_$3.log 2>&1
  grep -qx "ARMS_DONE $2 $3 $4 $5" $Z/logs/arms_$2_$3.log
}
run_am() {
  ( am_env $2; cd $S/ab/r1203/ana
    for f in 0 1 2; do
      T=vbam_${2}_${3}_f$f; ok=
      [ -f $AB_NE/steer_am/${T}_DONE ] && continue
      for RB in 60 36 24 12 8 4; do
        AB_STEER_ROWS=$RB $PY -u $Z/srv/vb_am.py amwin $T >> $Z/logs/am_$T.log 2>&1
        [ -f $AB_NE/steer_am/${T}_DONE ] && { ok=1; break; }
        tail -60 $Z/logs/am_$T.log | grep -qi "out of memory" || exit 3
        say "$1: out of memory at $RB rows"
      done
      [ -n "$ok" ] || exit 4
    done )
}
run_pb() {
  ( ID=$1 M=$2 ARM=$3 SF=$4 LIM=${5:-0} OUT=vb_$1; AF=arms_vb_$2_vec.json
    case $3 in sadi*|aus*) AF=arms_vb_$2_unit.json ;; esac
    [ -n "$6" ] && AF=arms_vb_$2_$6.json
    [ -f $A/pb/$AF ] || { say "$ID: no arm file $AF"; exit 5; }
    pb_env $M; TF=$((1 - SF)); NS=40; [ $M = g4 ] && NS=32
    [ $M = g4 ] || export ARR_THINK=1 PB_MAXTOK=8192
    export PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=prename PB_ARMFILE=$AF PB_PRENAME_MODE=precall
    ARGS=(); [ $LIM != 0 ] && ARGS=(--limit $LIM)
    for pass in 1 2 3; do
      { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_g$G ]; } && exit 9
      cd $A
      PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=0.90 setsid $PY -u $Z/srv/vb_serve_pb.py >> $Z/logs/serve_$OUT.log 2>&1 < /dev/null &
      SP=$!; echo $SP > $Z/state/server_g$G.pid
      for i in $(seq 1 180); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 5; done
      if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
        say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $Z/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 30; continue
      fi
      say "$ID server up"
      $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --subset screen --workers $NS "${ARGS[@]}" >> $Z/logs/run_$OUT.log 2>&1
      rc=$?
      st=$(curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats); echo "$st" >> $Z/logs/serve_$OUT.log
      export WS_STATS="$st"; say "$ID $(stats_line text)"; unset WS_STATS
      kill $SP; wait $SP 2> /dev/null; sleep 8
      lf=$($PY $S/basecmp/srv/bc_pb_left.py $A/pb/runs/$OUT.jsonl $A/pb/tasks.json $TF $LIM)
      say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2> /dev/null) left $lf"
      [ "$lf" = 0 ] && exit 0
    done
    exit 1 )
}
pick() {
  local T ID REST N x wait
  while read -r T ID REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $Z/done/$ID ] && continue
    [ "$(cat $Z/fail/$ID 2> /dev/null | wc -l)" -ge 2 ] && continue
    N=$(echo "$REST" | grep -o "after=[^ ]*" | cut -d= -f2); wait=
    for x in ${N//,/ }; do [ -e $Z/done/$x ] || wait=1; done
    [ -n "$wait" ] && continue
    REST=$(echo "$REST" | sed "s/ *after=[^ ]*//")
    mkdir $Z/claim/$ID 2> /dev/null || continue
    echo "$T $ID $REST"; return 0
  done < $QF
  return 1
}
[ "$1" = lib ] && return 0 2> /dev/null
grep -qw "$G" $Z/GPUS 2> /dev/null || { echo "GPU $G is not in $Z/GPUS (the user has not named it)"; exit 2; }
mkdir -p $Z/claim $Z/done $Z/fail $Z/logs $Z/state $Z/cap
echo $$ > $Z/state/lane_g$G.pid; say "lane start pid $$"
while true; do
  { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_g$G ]; } && { say "STOP"; exit 0; }
  if ! gpu_idle; then
    [ "$(cat $Z/state/busy_g$G 2> /dev/null)" = 1 ] || say "GPU $G not idle; waiting"
    echo 1 > $Z/state/busy_g$G; sleep 60; continue
  fi
  echo 0 > $Z/state/busy_g$G
  line=$(pick) || {
    left=$(grep -E "^(CP|AR|AM|PB|PL) " $QF | while read -r _ i _; do [ -e $Z/done/$i ] || echo $i; done | wc -l)
    [ "$left" = 0 ] && { say "queue finished"; exit 0; }
    sleep 60; continue; }
  set -- $line; T=$1; shift; ID=$1
  echo "$ID" > $Z/state/job_g$G; say "claim $line"; t0=$(date +%s)
  case $T in PB) run_pb "$@" ;; AM) run_am "$@" ;; CP) run_cap "$@" ;; AR) run_arms "$@" ;; PL) bash $Z/srv/vb_ad_pool.sh $G $2 ;; *) false ;; esac
  rc=$?
  if [ $T = PL ]; then for i in $(awk '!/^#/ && NF {print $1}' $Z/queue_ad.txt); do [ -e $Z/done/$i ] || [ -d $Z/claim/$i ] || rc=1; done; fi
  say "$ID rc=$rc $((($(date +%s) - t0) / 60)) min"
  echo idle > $Z/state/job_g$G
  [ $rc = 0 ] && touch $Z/done/$ID || { echo "$(date '+%F %T') rc=$rc" >> $Z/fail/$ID; rmdir $Z/claim/$ID 2> /dev/null; sleep 30; }
done
