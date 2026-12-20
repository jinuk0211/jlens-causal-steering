#!/bin/bash
# Table 11 Qwen cells (user 12-10, GPUs 3, 4, 5 only, after the E4B cells of t11_lanes.sh). bash tq_lanes.sh q4|q9
# q4 (ana): s0vio64, base_r linked from s0vio6, W16, two lanes on GPU 5 at PB_MEM ~0.46.
# q9 (pb9/ana): s0nm, base_r linked from s0nm64, W32 at PB_MEM 0.90 as pb9_chain.sh, one lane each on GPUs 3 and 4.
# {H1024, rH1024} x set folds on the dev units (lane a6000), prename window, shared GPU lock; then rreport. Log pb/logs/tq.log.
TREE=$1
LANE=a6000
B=/home/project-b/LJW/agentbench2
if [ "$TREE" = q9 ]; then
  W=$B/pb9/ana
  export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
  export PB_SERVER=pb_serve_v4.py PB_WORKERS=32 PB_NSEQ=32
  EXPS="s0nm"; NEED=44800; FIXMEM=0.90; LANES="3:18681 4:18682"
elif [ "$TREE" = q4 ]; then
  W=$B/ana
  export PB_SERVER=pb_serve_v4.py PB_WORKERS=16 PB_NSEQ=16
  EXPS="s0vio64"; NEED=22900; FIXMEM=""; LANES="5:18671 5:18672"
else
  echo "usage: tq_lanes.sh q4|q9"; exit 2
fi
LANES=${TQ_LANES:-$LANES}; cd $W
STOPF=pb/STOP_TQ; LG=$W/pb/logs/tq.log
G=${LANES%%:*}; PORT=18670
source $W/pb_lib.sh
LANES=${TQ_LANES:-$LANES}; cd $W
export AB_FORBIDDEN_GPUS=${TQ_FORBID:-0,1,2} CUDA_DEVICE_ORDER=PCI_BUS_ID
if [ -e pb/locks/tq${TQ_TAG}.pid ] && kill -0 "$(cat pb/locks/tq${TQ_TAG}.pid)" 2> /dev/null; then say "tq already running"; exit 0; fi
mkdir -p pb/locks/tq_jobs pb/locks/tq_tries
echo $$ > pb/locks/tq${TQ_TAG}.pid
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f2)_s$(echo $1 | cut -d: -f3)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/tq_tries/$(key $1) 2> /dev/null || echo 0; }
live() {
  local OUT=$(key $1)_$LANE p
  for p in $(pgrep -f "[p]b_serve_v4.py"); do
    tr '\0' '\n' < /proc/$p/environ 2> /dev/null | grep -q -x "PB_TAG=replay_$OUT" && return 0
  done
  pgrep -f "[p]b_replay.py .*--out $OUT " > /dev/null
}
alldone() { local j; for j in $JOBS; do done_j $j || return 1; done; return 0; }
left() { local j n=0; for j in $JOBS; do done_j $j || [ $(tries $j) -ge 3 ] || n=$((n + 1)); done; echo $n; }
job() {
  local EXP ARM SF
  IFS=: read EXP ARM SF <<< "$1"
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$EXP $ARM s$SF done"
}
run_locked() {
  local j=$1 K=$(key $1)
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
  if [ -e $STOPF ] || ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-; rmdir pb/locks/tq_jobs/$K
    stop; say "lane GPU $G:$PORT: guard2 refused, wait 300 s"; sleep 300; return
  fi
  if [ -n "$FIXMEM" ]; then export PB_MEM=$FIXMEM; else
    export PB_MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }'); fi
  say "lane GPU $G:$PORT: start $K (free $(free_mb $G) MiB, PB_MEM $PB_MEM, try $(tries $j))"
  ( job $j ) &
  local jp=$! i
  for i in $(seq 1 120); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $jp 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  wait $jp
  local rc=$?
  if ! done_j $j; then
    echo $(( $(tries $j) + 1 )) > pb/locks/tq_tries/$K
    rmdir pb/locks/tq_jobs/$K
    say "lane GPU $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up ($TREE)"
  while :; do
    stop
    alldone && { say "lane GPU $G:$PORT: all done"; return 0; }
    [ "$(left)" = 0 ] && { say "lane GPU $G:$PORT: nothing left to try"; return 0; }
    local pick="" j
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      live $j && continue
      mkdir pb/locks/tq_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
T11=$B/pbg/ana
[ -n "$TQ_NOWAIT" ] || until grep -q T11_E4B_DONE $T11/pb/logs/t11.log 2> /dev/null; do
  [ -e $STOPF ] && { say "STOP before start"; exit 0; }
  kill -0 "$(cat $T11/pb/locks/t11.pid 2> /dev/null)" 2> /dev/null || break
  sleep 60
done
say "tq lanes start ($TREE: $LANES), E4B: $(grep -c T11_E4B_DONE $T11/pb/logs/t11.log) done marker"
for L in $LANES; do lane ${L%%:*} ${L##*:} & sleep 30; done
wait
stop
alldone || { say "tq $TREE: replays left after 3 tries, stop before rreport"; exit 5; }
say "all 4 replays done ($TREE)"
for E in $EXPS; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
say "TQ_DONE $TREE"
