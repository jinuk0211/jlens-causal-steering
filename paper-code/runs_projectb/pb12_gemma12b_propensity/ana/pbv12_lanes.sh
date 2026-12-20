#!/bin/bash
# Violation-concept neurons up in the thoughts, Gemma-4-12B-it PB step 0, dev units of s0nm64t (user 12-07: find the cause on Gemma and
# make it align). s0vtb: E13 rule (pbv12_select.py: VIO_STEMS, L12-36, 8 lowest AUROC, +0.1 x resnorm, radd) x bulk_med[l] / resnorm[l]
# (12B outlier dims: resnorm / bulk 3.98); s0vtb2 = twice that (12-07 15:5x, after E4B bulk 42% vs x1 27%); pre-call window. {H1024, rH1024} x set folds x 2 = 8 replays, one server
# per GPU at PB_MEM 0.92 on GPUs 4 and 5 once the E4B pbv run (pbg/ana/pb/locks/pbv.pid) is over; shared GPU lock as
# pbwx_lanes.sh. Then rreport s0vtb. Log pb/logs/pbv12.log. Stop: pb/STOP_PBV12.
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pb12/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24
STOPF=pb/STOP_PBV12; LG=$W/pb/logs/pbv12.log
G=4; PORT=18581
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pb12 AB_MODEL=$PB_MODEL AB_REV=$PB_REV
if [ -e pb/locks/pbv12.pid ] && kill -0 "$(cat pb/locks/pbv12.pid)" 2> /dev/null; then say "pbv12 already running"; exit 0; fi
echo $$ > pb/locks/pbv12.pid
mkdir -p pb/locks/pbv12_jobs pb/locks/pbv12_tries
NEED=45500
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
EXPS="s0vtb:precall:0 s0vtb2:precall:0"
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f4)_s$(echo $1 | cut -d: -f5)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/pbv12_tries/$(key $1) 2> /dev/null || echo 0; }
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
    flock -u 8; exec 8>&-; rmdir pb/locks/pbv12_jobs/$K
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
    echo $(( $(tries $j) + 1 )) > pb/locks/pbv12_tries/$K
    rmdir pb/locks/pbv12_jobs/$K
    say "lane GPU $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  if [ $G != 3 ]; then
    while [ -e $B/pbg/ana/pb/locks/pbv.pid ] && kill -0 "$(cat $B/pbg/ana/pb/locks/pbv.pid)" 2> /dev/null; do
      stop; alldone && return 0; sleep 60
    done
    say "lane GPU $G:$PORT: E4B pbv run finished, joining"
  fi
  while :; do
    stop
    alldone && { say "lane GPU $G:$PORT: all done"; return 0; }
    [ "$(left)" = 0 ] && { say "lane GPU $G:$PORT: nothing left to try"; return 0; }
    local pick="" j
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      live $j && continue
      mkdir pb/locks/pbv12_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
say "pbv12 lanes start (GPUs 4, 5 after the E4B pbv run; one server per GPU, shared GPU lock; GPU 3 left: another user)"

lane 4 18581 &
lane 5 18582 &
wait
stop
alldone || { say "pbv12: replays left after 3 tries, stop before the summary"; exit 5; }
say "all 8 replays done"
for E in s0vtb s0vtb2; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
say "PBV12_DONE"
