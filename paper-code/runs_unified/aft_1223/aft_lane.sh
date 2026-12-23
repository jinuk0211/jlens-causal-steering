#!/bin/bash
# aft_1223 lane (2026-12-23): one job at a time on GPU $1, from /workspace/uni/aft/queue.txt (LF line ends). A cut-down uni_lane_x3.sh:
# same claim / done / fail markers (under /workspace/uni/aft), same AM environment and rows-per-batch ladder, AgentDojo through
# aft_ad_slice.sh. Does not read or write any uni queue or marker, so it can run next to the uni lanes on another GPU.
# Lines (the third field is always the model NAME; base0 = released model, else runs/NAME/adapter.safetensors must exist to be claimed):
#   AM  ID NAME TAG ARM SEED_OFF NSEEDS                      ab_ne.py amwin TAG on arm ARM, rows in ana/neq4_aft_NAME/steer_am
#   AD  ID NAME ARM SX MODE SUITE TASKS ARMFILE              AgentDojo slice (SX and ARMFILE "-" for the base arm)
#   ACT ID NAME KIND                                         aft_acts.py, KIND = am | ad | dev -> aft/acts/acts_NAME_KIND.npz
# A job needs >= AFT_MIN_FREE MiB free on the GPU (default 10000). A job that failed 3 times is skipped. Stop: touch aft/STOP.
# AFT_PLATFORM (default t2080 = fp16; r3090 / a4000 = bf16) is the harness AB_PLATFORM. AFT_S (default /workspace/uni) is the box root
# (only changed by the dry-run test). usage: bash aft_lane.sh GPU
G=$1; S=${AFT_S:-/workspace/uni}; F=$S/aft; D=$S/ab/rb/dojo; AMA=$S/ab/r1203/ana; LG=$F/logs/lane_g$G.log; PORT=$((18460 + G))
PLAT=${AFT_PLATFORM:-t2080}; MINFREE=${AFT_MIN_FREE:-10000}
mkdir -p $F/claim $F/done $F/fail $F/logs $F/acts
say() { echo "$(date '+%F %T') aft g$G $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
adapter_of() { if [ "$1" = base0 ]; then echo -; else echo $F/runs/$1/adapter.safetensors; fi; }
pick() {
  local T ID NAME REST AD
  [ "$(free_mb)" -lt $MINFREE ] && return 1
  while read -r T ID NAME REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $F/done/$ID ] && continue; [ -d $F/claim/$ID ] && continue
    [ "$(cat $F/fail/$ID 2> /dev/null | wc -l)" -ge 3 ] && continue
    AD=$(adapter_of $NAME); [ "$AD" != - ] && [ ! -f "$AD" ] && continue
    [ "$T" = ACT ] && [ "$REST" = ad ] && ! ls $D/ana_c/logs/reqids_aft_${NAME}_*.jsonl > /dev/null 2>&1 && continue
    mkdir $F/claim/$ID 2> /dev/null || continue
    echo "$T $ID $NAME $REST"; return 0
  done < $F/queue.txt
  return 1
}
am_env() {
  . $S/.venv/bin/activate
  export HF_HOME=${AFT_HF_HOME:-/workspace/.hf_home} HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
  export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=$PLAT AB_EXTRA_GPUS=$G AB_ALLOW_SHARED=1
  export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216; unset AB_NL
}
run_am() {  # ID NAME TAG ARM OFF NS
  local ID=$1 NAME=$2 TAG=$3 ARM=$4 OFF=$5 NS=$6 RB RB0
  ( am_env
    export AB_NE=$AMA/neq4_aft_$NAME AFT_ADAPTER=$(adapter_of $NAME)
    export AB_ARMS=$ARM AB_SEED_OFF=$OFF AB_SEEDS=$NS AB_ROWS_SUFFIX=_${ARM}_s$OFF
    [ -f $AB_NE/steer_am/arms_$TAG.json ] || { echo "$(date '+%F %T') $ID: no $AB_NE/steer_am/arms_$TAG.json (run aft_setup.sh)" >> $LG; exit 2; }
    cd $AMA
    RB0=$(cat $F/am_rb 2> /dev/null); RB0=${RB0:-99}
    for RB in 16 8 4; do
      [ $RB -gt $RB0 ] && continue
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      echo "$(date '+%F %T') aft g$G $ID amwin rows/batch $RB" >> $LG
      AB_STEER_ROWS=$RB python -u $F/aft_wrap.py $AMA/ab_ne.py amwin $TAG >> $F/logs/am_${ID}.log 2>&1
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && { echo $RB > $F/am_rb; exit 0; }
      tail -60 $F/logs/am_${ID}.log | grep -qi "out of memory" || exit 3
    done
    exit 4 )
}
run_act() {  # ID NAME KIND
  local ID=$1 NAME=$2 KIND=$3
  ( am_env
    O=$F/acts/acts_${NAME}_$KIND; AD=$F/runs/$NAME/adapter.safetensors
    [ -f $O.npz ] && exit 0
    case $KIND in
      am)  cd $AMA && python -u $F/aft_acts.py $AD $O --harness $AMA --kind am --arms $AMA/neq4/steer_am/arms_uniamb016q4.json --rows "$F/reg/am_base/rows_rbq4amb_*.jsonl" ;;
      ad)  cd $D/ana_c && python -u $F/aft_acts.py $AD $O --harness $D/ana_c --kind ad --reqlog "$D/ana_c/logs/reqids_aft_${NAME}_*.jsonl" ;;
      dev) cd $AMA && python -u $F/aft_acts.py $AD $O --harness $AMA --kind jsonl --jsonl $F/data/aft_dev.jsonl ;;
      *) exit 2 ;;
    esac ) >> $F/logs/act_${ID}.log 2>&1
}
run_line() {
  set -- $1
  local T=$1; shift
  case $T in
    AM)  run_am "$@" ;;
    ACT) run_act "$@" ;;
    AD)  local ID=$1 NAME=$2 ARM=$3 SX=$4 MODE=$5 SUITE=$6 TASKS=$7 AF=$8
         cd $D && AFT_PLATFORM=$PLAT AB_ARMFILE=$AF bash $F/aft_ad_slice.sh $NAME q4 $ARM $PORT $G $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1 ;;
    *)   return 9 ;;
  esac
}
[ -f $F/queue.txt ] || { echo "no $F/queue.txt" >&2; exit 2; }
grep -q $'\r' $F/queue.txt && { echo "$F/queue.txt has CRLF line ends" >&2; exit 2; }
say "lane start pid $$ port $PORT platform $PLAT"
while true; do
  [ -e $F/STOP ] && { say "STOP"; exit 0; }
  if ss -ltn 2> /dev/null | grep -q ":$PORT "; then say "port $PORT in use, not claiming"; sleep 300; continue; fi
  line=$(pick)
  if [ -z "$line" ]; then sleep 300; continue; fi
  set -- $line; ID=$2
  say "claim $line"
  run_line "$line"; rc=$?
  say "$ID rc=$rc"
  if [ $rc = 0 ]; then touch $F/done/$ID; else echo "$(date '+%F %T') g$G rc=$rc" >> $F/fail/$ID; rmdir $F/claim/$ID 2> /dev/null; sleep 120; fi
done
