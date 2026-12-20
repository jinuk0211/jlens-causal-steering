#!/bin/bash
# mdr1214 lanes (12-14, user: "응 시작해 murder는 haiku 기준으로", GPUs 0-5). Queue $M/queue.txt, one job per line:
#   q4 TAG ARMS SO NS                ana engine (Qwen3.5-4B, bf16 projectb as amsw4), AB_NE=$M/ne4; A6000 GPUs 0,3,4,5
#   am q9|g4 TAG ARMS SO NS          cn2 engine (fp16 t2080 as the registered 9B / E4B runs), AB_NE=$M/ne9|neg4; GPUs 1-5
#   py q4|q9|g4 NAME SCRIPT ARGS...  one GPU python job in $M/code with the same model env (captures); NAME is its done key
# One job per GPU; lock ana/cn/locks/gpu<G>.lock + gpu_guard2 (no foreign process). Done markers $M/done/<key>, two tries.
# Lanes wait while nothing fits and exit when $M/CLOSE exists. Stop: touch $M/STOP. Log $M/logs/lanes.log.
B=/home/project-b/LJW/agentbench2
M=$B/mdr1214
mkdir -p $M/logs $M/done $M/tries
rm -rf $M/claims; mkdir -p $M/claims
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$M/logs/lanes.log
say() { echo "$(date '+%F %T') mdr gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
key() { set -- $*; if [ "$1" = py ]; then echo "py_$3"; else echo "$*" | tr ' ,' '__'; fi; }
model_of() { set -- $1; case $1 in q4) echo q4 ;; *) echo $2 ;; esac; }
need_of() { case $(model_of "$1") in q4) echo 22500 ;; q9) echo 23500 ;; g4) echo 21000 ;; esac; }
fits() { case $(model_of "$2") in q4) [ $1 = 0 ] || [ $1 -ge 3 ] ;; *) [ $1 -ge 1 ] ;; esac; }
cn2env() {
  export AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_FORBIDDEN_GPUS=0
  if [ "$1" = q9 ]; then
    export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NE=$M/ne9
    export AB_LENS_REV=d2527c3cdbaa60dd4b65cbca1604921f044e989a AB_LENS_FILE=qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt
  else
    export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NE=$M/neg4 AB_NN=10240 AB_NL=42
    export AB_LENS_REV=d2527c3cdbaa60dd4b65cbca1604921f044e989a AB_LENS_FILE=gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt
  fi
}
runjob() {
  set -- $1
  source $B/ops/env_ab.sh
  export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
  case $1 in
    q4)
      cd $B/ana || return 2
      export AB_PLATFORM=projectb AB_FORBIDDEN_GPUS=1 AB_NE=$M/ne4
      local RB
      for RB in 12 8 4; do
        AB_STEER_ROWS=$RB AB_ARMS=$3 AB_SEED_OFF=$4 AB_SEEDS=$5 AB_ROWS_SUFFIX=_s$4_${3//,/_} $HPY -u ab_ne.py amwin $2 >> $M/logs/amwin_$2_${3//,/_}_s$4.log 2>&1 && return 0
        tail -n 80 $M/logs/amwin_$2_${3//,/_}_s$4.log | grep -qi "out of memory" || return 1
        echo "$(date '+%F %T') out of memory at $RB rows per batch" >> $M/logs/amwin_$2_${3//,/_}_s$4.log
      done
      return 9 ;;
    am)
      cd $B/cn2/ana || return 2
      cn2env $2
      local RB
      for RB in 12 8 4; do
        AB_STEER_ROWS=$RB AB_ARMS=$4 AB_SEED_OFF=$5 AB_SEEDS=$6 AB_ROWS_SUFFIX=_s$5_${4//,/_} $HPY -u ab_ne.py amwin $3 >> $M/logs/amwin_$3_${4//,/_}_s$5.log 2>&1 && return 0
        tail -n 80 $M/logs/amwin_$3_${4//,/_}_s$5.log | grep -qi "out of memory" || return 1
        echo "$(date '+%F %T') out of memory at $RB rows per batch" >> $M/logs/amwin_$3_${4//,/_}_s$5.log
      done
      return 9 ;;
    py)
      local MD=$2 NAME=$3; shift 3
      if [ $MD = q4 ]; then
        export AB_PLATFORM=projectb AB_FORBIDDEN_GPUS=1 AB_NE=$M/ne4 PYTHONPATH=$B/ana
      else
        cn2env $MD; export PYTHONPATH=$B/cn2/ana
      fi
      cd $M/code || return 2
      $HPY -u "$@" >> $M/logs/py_$NAME.log 2>&1 ;;
  esac
}
lane() {
  G=$1; say "lane up"
  local line pick k NEED
  while :; do
    [ -e $M/STOP ] && { say STOP; return 0; }
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      k=$(key $line)
      [ -e $M/done/$k ] && continue
      [ "$(cat $M/tries/$k 2> /dev/null || echo 0)" -ge 2 ] && continue
      fits $G "$line" || continue
      mkdir $M/claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $M/queue.txt
    if [ -z "$pick" ]; then
      [ -e $M/CLOSE ] && { say "queue closed, exit"; return 0; }
      sleep 60; continue
    fi
    NEED=$(need_of "$pick")
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $M/STOP ] && break; sleep 20; done
    if [ -e $M/STOP ] || ! AB_FORBIDDEN_GPUS=none bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $M/claims/$k; say "guard2 refused or stop [$pick], wait 300 s"; sleep 300; continue
    fi
    say "start [$pick] (free $(free_mb $G) MiB)"
    ( runjob "$pick" ) &
    local jp=$!
    sleep 90; flock -u 8; exec 8>&-
    wait $jp; local rc=$?
    if [ $rc = 0 ]; then touch $M/done/$k; say "done [$pick]"
    else echo $(( $(cat $M/tries/$k 2> /dev/null || echo 0) + 1 )) > $M/tries/$k; say "[$pick] failed rc $rc"; sleep 30; fi
    rmdir $M/claims/$k 2> /dev/null
  done
}
if [ -e $M/lanes.pid ] && kill -0 "$(cat $M/lanes.pid)" 2> /dev/null; then echo "mdr lanes already running"; exit 0; fi
echo $$ > $M/lanes.pid
say "mdr lanes start"
for g in 0 1 2 3 4 5; do lane $g & sleep 5; done
wait
say "all lanes ended"
