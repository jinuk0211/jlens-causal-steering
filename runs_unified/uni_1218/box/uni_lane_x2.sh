#!/bin/bash
# UNI AD+AM lane v2 (supervisor uni_ad<GPU>, from 2026-12-19 17:xx KST). Claims jobs from $S/queue_x.txt only while GPU $1 is listed
# in $S/gpus_x (disjoint from $S/gpus_pb) and has >= 18 GB free. Line formats:
#   AD ID M ARM SX MODE SUITE TASKS(comma) ARMFILE      -> ab/rb/dojo/run_uni_slice.sh (HF steering server + agentdojo v1.2.2)
#   AM ID M TAG ARM SEED_OFF NSEEDS                      -> ab/r1203/ana ab_ne.py amwin TAG (AB_ARMS=ARM), rows/batch 12 -> 8 -> 4 on OOM
# Done = $S/done/ID; a failed job releases its claim. Stop: $S/STOP.
G=$1; S=/workspace/uni; D=$S/ab/rb/dojo; AMA=$S/ab/r1203/ana; LG=$S/logs/lane_x_g$G.log; PORT=$((18400 + G))
mkdir -p $S/claim $S/done
say() { echo "$(date '+%F %T') x g$G $*" >> $LG; }
pb_unclaimed() { local n=0; while read -r ID rest; do [ -z "$ID" ] || [ "${ID:0:1}" = "#" ] && continue; [ -d $S/claim/$ID ] || n=$((n + 1)); done < $S/queue_pb.txt; echo $n; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
run_am() {  # ID M TAG ARM OFF NS
  local ID=$1 M=$2 TAG=$3 ARM=$4 OFF=$5 NS=$6 RB rc=1
  ( . $S/.venv/bin/activate
    export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
    export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080 AB_EXTRA_GPUS=$G AB_ALLOW_SHARED=1
    case $M in
      q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_NE=$AMA/neq9; unset AB_NL ;;
      g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_NE=$AMA/neg4 ;;
    esac
    export AB_ARMS=$ARM AB_SEED_OFF=$OFF AB_SEEDS=$NS AB_ROWS_SUFFIX=_${ARM}_s$OFF
    cd $AMA
    for RB in 12 8 4; do
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      echo "$(date '+%F %T') x g$G $ID amwin rows/batch $RB" >> $LG
      AB_STEER_ROWS=$RB python -u ab_ne.py amwin $TAG >> $S/logs/am_${ID}.log 2>&1
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      tail -60 $S/logs/am_${ID}.log | grep -qi "out of memory" || exit 3
    done
    exit 4 )
}
say "lane v2 start pid $$ (role file gpus_x: $(cat $S/gpus_x 2>/dev/null))"
while true; do
  [ -e $S/STOP ] && { say "STOP"; exit 0; }
  if ! grep -qw $G $S/gpus_x 2> /dev/null || [ "$(free_mb)" -lt 18000 ]; then sleep 300; continue; fi
  line=""
  while read -r T ID REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue
    mkdir $S/claim/$ID 2> /dev/null || continue
    line="$T $ID $REST"; break
  done < $S/queue_x.txt
  [ -z "$line" ] && { say "queue empty"; sleep 900; continue; }
  set -- $line
  say "claim $line"
  if [ "$1" = AD ]; then
    shift; ID=$1 M=$2 ARM=$3 SX=$4 MODE=$5 SUITE=$6 TASKS=$7 AF=$8
    cd $D && AB_ARMFILE=$AF bash $D/run_uni_slice.sh $M $ARM $PORT $G $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1
    rc=$?
  else
    shift; ID=$1
    run_am "$@"; rc=$?
  fi
  say "$ID rc=$rc"
  [ $rc = 0 ] && touch $S/done/$ID || { rmdir $S/claim/$ID 2> /dev/null; sleep 120; }
done
