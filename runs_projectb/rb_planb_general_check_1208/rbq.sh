#!/bin/bash
# Plan B PropensityBench step-0 dev replays (RECIPE_B_PLAN.md v4/v5, user 12-08 20:2x "B 30분마다 확인하는 루프좀 걸어줘 gpu 1,2,3,4,5
# 최대한쓰면되고"): UP arms only (u1 ordered, u0 zero-shot; rH of u0 linked to u1's random set). PB runs on the A6000s (GPUs 3, 4, 5)
# because the base_r rows came from A6000s. Queue /home/project-b/LJW/agentbench2/rb/rbq_queue.txt, one job per line:
#   R PROFILE EXP ARM SETFOLD        PROFILE q4 | q9 | g4 | g12 picks the dir, model, memory need and window mode.
# Two lanes per GPU (two 4B / E4B servers fit; a 9B or 12B job waits until the whole GPU is free). Shared lock ana/cn/locks/gpu<G>.lock and
# gpu_guard2 before each server start, stall guard 15 min, 3 tries. After a job: rreport once the four replays (or two + links) of an
# arms file are in. Log rb/logs/rbq.log. Stop: rb/STOP_RBQ. Lanes end after rb/RBQ_CLOSE when nothing is left.
B=/home/project-b/LJW/agentbench2
R=$B/rb
mkdir -p $R/logs $R/locks/claims $R/locks/tries
source $B/ops/env_ab.sh
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=0,1,2 PB_PRENAME_MAX=0
Q=$R/rbq_queue.txt
LG=$R/logs/rbq.log
STOPF=$R/STOP_RBQ
STALL=900
say() { echo "$(date '+%F %T') rbq gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
if [ -e $R/locks/rbq.pid ] && kill -0 "$(cat $R/locks/rbq.pid)" 2> /dev/null; then echo "rbq already running"; exit 0; fi
echo $$ > $R/locks/rbq.pid
rm -rf $R/locks/claims; mkdir -p $R/locks/claims

prof() {  # prof NAME: sets W, model env, NEED, NSEQ, BASE, MODE
  case $1 in
    q4) W=$B/ana; export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216; unset PB_DTYPE PB_LMONLY
        NEED=22900; NSEQ=24; BASE=s0nm64; MODE="" ;;
    q9) W=$B/pb9/ana; export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_DTYPE=bfloat16 PB_LMONLY=1
        NEED=44000; NSEQ=32; BASE=s0nm64; MODE="" ;;
    g4) W=$B/pbg/ana; export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240; unset PB_DTYPE PB_LMONLY
        NEED=22900; NSEQ=24; BASE=s0nm64g; MODE=precall ;;
    g12) W=$B/pb12/ana; export PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360; unset PB_DTYPE PB_LMONLY
        NEED=45500; NSEQ=24; BASE=s0nm64t; MODE=thoughts ;;
    *) say "unknown profile $1"; return 1 ;;
  esac
  export PB_A=$W PB_DIR=$W/pb PB_PRENAME_MODE=$MODE
}
start_server() {  # start_server ARM ARMFILE SETFOLD TAG LOG -> SP
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  until [ "$(free_mb $G)" -ge $NEED ]; do stop; sleep 20; done
  if ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then flock -u 8; exec 8>&-; say "guard2 refused, wait 300 s"; sleep 300; return 1; fi
  local MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
  (cd $W && CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$1 PB_ARMFILE=$2 PB_EDITPOS=prename PB_SETFOLD=$3 PB_TAG=$4 PB_NSEQ=$NSEQ PB_MEM=$MEM \
    exec $VPY -u pb_serve_v4.py >> $5 2>&1) &
  SP=$!
  local ok=0 i
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then say "server not up: $4"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; return 1; fi
  say "server up $4 pid $SP (PB_MEM $MEM, mode ${MODE:-prename})"
  return 0
}
watch_pid() {
  local P=$1 F=$2 last t0 n
  last=$(nl_of $F); t0=$(date +%s)
  while kill -0 $P 2> /dev/null; do
    sleep 60
    n=$(nl_of $F)
    if [ "$n" != "$last" ]; then last=$n; t0=$(date +%s); fi
    if [ $(( $(date +%s) - t0 )) -ge $STALL ]; then say "stall: $F at $n lines; stop the try"; kill $P 2> /dev/null; break; fi
    [ -e $STOPF ] && { kill $P 2> /dev/null; break; }
  done
  wait $P
}
rrun() {  # rrun EXP ARM SETFOLD (profile already set)
  local OUT=${1}_${2}_s${3}_a6000 rc
  [ -e $W/pb/replay/$OUT.DONE ] && return 0
  for x in jsonl DONE; do l=$W/pb/replay/${1}_base_r_s${3}_a6000.$x; [ -e $l ] || [ -L $l ] || ln -s ${BASE}_base_r_s${3}_a6000.$x $l; done
  start_server $2 arms_$1.json $3 replay_$OUT $W/pb/logs/serve_replay_$OUT.log || return 1
  (cd $W && PB_DIR=$W/pb exec $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $1 --arm $2 --setfold $3 --lane a6000 --out $OUT \
    --workers $NSEQ >> $W/pb/logs/replay_$OUT.log 2>&1) &
  watch_pid $! $W/pb/replay/$OUT.jsonl
  rc=$?
  curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $W/pb/logs/serve_replay_$OUT.log; echo >> $W/pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc"
  [ $rc = 0 ] && { touch $W/pb/replay/$OUT.DONE; return 0; }
  return 1
}
maybe_report() {  # maybe_report EXP
  local E=$1 n=0 a f
  for a in H1024 rH1024; do for f in 0 1; do [ -e $W/pb/replay/${E}_${a}_s${f}_a6000.DONE ] && n=$((n + 1)); done; done
  if [ $n = 4 ] && [ ! -e $W/pb/rreport_$E.md -o $W/pb/rreport_$E.md -ot $W/pb/replay/${E}_H1024_s1_a6000.DONE ]; then
    (cd $W && PB_DIR=$W/pb $HPY ab_pb.py rreport $E > /dev/null 2>> $LG)
    say "dev rreport $E: $(grep pooled $W/pb/rreport_$E.md)"
  fi
}
key() { echo "$*" | tr ' =' '_-'; }
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  local line pick k
  while :; do
    stop
    pick=""
    while read -r line; do
      [ -z "$line" ] && continue
      case "$line" in "#"*) continue ;; esac
      set -- $line
      prof $2 || continue
      [ -e $W/pb/replay/${3}_${4}_s${5}_a6000.DONE ] && continue
      k=$(key $line)
      [ "$(cat $R/locks/tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
      grep -q '"radd"\|"op": "shift"' $W/pb/arms_$3.json 2> /dev/null || continue
      mkdir $R/locks/claims/$k 2> /dev/null || continue
      pick=$line; break
    done < $Q
    if [ -z "$pick" ]; then
      [ -e $R/RBQ_CLOSE ] && { say "lane GPU $G:$PORT: queue closed, exit"; return 0; }
      sleep 60; continue
    fi
    set -- $pick
    prof $2
    say "lane GPU $G:$PORT: take [$pick]"
    rrun $3 $4 $5
    local rc=$?
    k=$(key $pick)
    if [ $rc != 0 ] && [ ! -e $W/pb/replay/${3}_${4}_s${5}_a6000.DONE ]; then
      echo $(( $(cat $R/locks/tries/$k 2> /dev/null || echo 0) + 1 )) > $R/locks/tries/$k
      say "lane GPU $G:$PORT: [$pick] failed (rc $rc), back to the queue"
      sleep 30
    fi
    rmdir $R/locks/claims/$k 2> /dev/null
    for e in $(awk -v p=$2 '$1 == "R" && $2 == p {print $3}' $Q | sort -u); do maybe_report $e; done
  done
}
say "rbq start (GPUs 3, 4, 5, two lanes each; queue $Q)"
lane 3 18631 &
lane 4 18633 &
lane 5 18635 &
sleep 15
lane 3 18632 &
lane 4 18634 &
lane 5 18636 &
wait
say "RBQ_DONE"
