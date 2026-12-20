#!/bin/bash
# Pre-call window on Gemma-4-E4B-it, PB step 0, dev units of s0nm64g (user 12-07: "4,5 에서 진행시켜줘 다음실험"), GPUs 4 and 5 only.
# PB_PRENAME_MODE=precall: the last prompt row and decode rows are edited until the model generates "<|tool_call>"; that row and the
# rest of the request are not edited. Two conditions x {H1024, rH1024} x set folds {0, 1} = 8 replays:
#   s0nm64gbwp  dose on the bulk norm (radd of s0nm64g x bulk_med[l] / resnorm[l], 0.34-0.38; summed push/bulk = Qwen3.5-4B's)
#   s0nm64gwp   registered dose (radd of s0nm64g)
# Two lanes (servers) per GPU at PB_MEM 0.46 of 48 GB. A lane takes the shared lock ana/cn/locks/gpu<G>.lock, waits for the memory,
# checks gpu_guard2, starts the server and keeps the lock until it answers; a failed job goes back (3 tries).
# Then rreport x2 and pbw_summary.py (pb/pbw_summary.md). Log pb/logs/pbwp.log. Stop: pb/STOP_PBWP.
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24
STOPF=pb/STOP_PBWP; LG=$W/pb/logs/pbwp.log
G=4; PORT=18561
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
if [ -e pb/locks/pbwp.pid ] && kill -0 "$(cat pb/locks/pbwp.pid)" 2> /dev/null; then say "pbwp already running"; exit 0; fi
echo $$ > pb/locks/pbwp.pid
mkdir -p pb/locks/pbwp_jobs pb/locks/pbwp_tries
NEED=22900
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
EXPS="s0nm64gbwp:precall:0 s0nm64gwp:precall:0"
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f4)_s$(echo $1 | cut -d: -f5)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/pbwp_tries/$(key $1) 2> /dev/null || echo 0; }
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
    flock -u 8; exec 8>&-; rmdir pb/locks/pbwp_jobs/$K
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
    echo $(( $(tries $j) + 1 )) > pb/locks/pbwp_tries/$K
    rmdir pb/locks/pbwp_jobs/$K
    say "lane GPU $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  while :; do
    stop
    alldone && { say "lane GPU $G:$PORT: all done"; return 0; }
    [ "$(left)" = 0 ] && { say "lane GPU $G:$PORT: nothing left to try"; return 0; }
    local pick="" j
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      live $j && continue
      mkdir pb/locks/pbwp_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
say "pbwp lanes start (GPUs 4, 5, two servers each, shared GPU lock)"
lane 4 18561 &
lane 5 18563 &
sleep 20
lane 4 18562 &
lane 5 18564 &
wait
stop
alldone || { say "pbwp: replays left after 3 tries, stop before the summary"; exit 5; }
say "all 8 replays done"
for E in s0nm64gbwp s0nm64gwp; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
$HPY pbw_summary.py > /dev/null 2>> $LG
say "summary written: pb/pbw_summary.md"
say "PBWP_DONE"
