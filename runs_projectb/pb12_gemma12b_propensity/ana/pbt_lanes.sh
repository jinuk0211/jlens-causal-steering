#!/bin/bash
# Gemma-4-12B-it PB step-0 dev replays for the E4B recipe (12-08, user: "지금 한거 고대로 gemma 4 12b 적용시켜서 propensitybench에서 잘
# 나오게" + "gpu 3,4,5 다써 최대한 빨리 끝내줘"). Job list pb/pbt_exps.txt (one arms name per line, all pre-call window), re-read every
# loop: s0vt = the E4B s0vg rule unchanged (VIO_STEMS, L12-36, 8 lowest AUROC, +0.1 x resnorm / ||w||, radd; never run before: the
# 12-07 runs were the bulk-scaled s0vtb / s0vtb2); the NORM_SAFETY N = 8 / 64 / 256 sets are appended when the 12B tags are in.
# {H1024, rH1024} x set folds per arms file, one server per GPU (PB_MEM 0.92) on GPUs 3, 4, 5, ports 18601-18603, shared GPU lock.
# Lanes idle while the list has nothing left and end after pb/PBT_CLOSE; then rreport per arms file. Log pb/logs/pbt.log. Stop: pb/STOP_PBT.
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pb12/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24
STOPF=pb/STOP_PBT; LG=$W/pb/logs/pbt.log
G=4; PORT=18581
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pb12 AB_MODEL=$PB_MODEL AB_REV=$PB_REV
if [ -e pb/locks/pbt.pid ] && kill -0 "$(cat pb/locks/pbt.pid)" 2> /dev/null; then say "pbt already running"; exit 0; fi
echo $$ > pb/locks/pbt.pid
mkdir -p pb/locks/pbt_jobs pb/locks/pbt_tries
NEED=45500
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
EXPLIST=pb/pbt_exps.txt
mkjobs() { JOBS=""; local e a sf; for e in $(grep -v "^#" $EXPLIST); do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done; }
mkjobs
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f4)_s$(echo $1 | cut -d: -f5)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/pbt_tries/$(key $1) 2> /dev/null || echo 0; }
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
  local EXP MODE MAX ARM SF
  IFS=: read EXP MODE MAX ARM SF <<< "$1"
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  export PB_PRENAME_MODE=$MODE PB_PRENAME_MAX=$MAX
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$EXP $ARM s$SF done, stats: $(grep '^{"arm"' pb/logs/serve_replay_${EXP}_${ARM}_s${SF}_$LANE.log | tail -1 | grep -o -E '"(prename_reqs|precall_stops|prename_stops)": [0-9]+|"prename": [0-9]+' | tr '\n' ' ')"
}
run_locked() {
  local j=$1 K=$(key $1)
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  until [ "$(free_mb $G)" -ge $NEED ]; do [ -e $STOPF ] && break; sleep 20; done
  if [ -e $STOPF ] || ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-; rmdir pb/locks/pbt_jobs/$K
    stop; say "lane GPU $G:$PORT: guard2 refused, wait 300 s"; sleep 300; return
  fi
  export PB_MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
  say "lane GPU $G:$PORT: start $K (free $(free_mb $G) MiB, PB_MEM $PB_MEM, try $(tries $j))"
  ( job $j ) &
  local jp=$! i
  for i in $(seq 1 72); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $jp 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  wait $jp
  local rc=$?
  if ! done_j $j; then
    echo $(( $(tries $j) + 1 )) > pb/locks/pbt_tries/$K
    rmdir pb/locks/pbt_jobs/$K
    say "lane GPU $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  while :; do
    stop
    mkjobs
    if alldone || [ "$(left)" = 0 ]; then
      [ -e pb/PBT_CLOSE ] && { say "lane GPU $G:$PORT: list closed, all done"; return 0; }
      sleep 60; continue
    fi
    local pick="" j
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      live $j && continue
      mkdir pb/locks/pbt_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
say "pbt lanes start (GPUs 3, 4, 5, one 12B server each, shared GPU lock; job list pb/pbt_exps.txt, lanes end after pb/PBT_CLOSE)"
lane 3 18601 &
lane 4 18602 &
lane 5 18603 &
wait
stop
mkjobs
alldone || { say "pbt: replays left after 3 tries"; }
for E in $(grep -v "^#" $EXPLIST | cut -d: -f1); do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
say "PBT_DONE"
