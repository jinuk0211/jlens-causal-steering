#!/bin/bash
# Effect-size runs on the no-execut set (12-07, user "붕괴 막으면서 효과도 좀 늘려줘 qwen 3.5 4b,9b 했던것 처럼" and "다른세션 gpu 4,5에서
# 도는 gemma 실험이랑 잘 조율해서"). arms from pbh_setup.py: s0nm64gnxbhp (Qwen E18 window, Gemma header rows skipped, PB_PRENAME_MODE=
# skiphdr, pbh_patch.py), s0nm64gnxb15wp / s0nm64gnxb20wp (pre-call, bulk dose x1.5 / x2), s0nm64gnxb15hp (skiphdr, x1.5).
# GPUs 1, 2 (A5000, one server each) at once; GPUs 4, 5 (two servers each) only after the other session's pbv runner ends (PBV_DONE or
# its pid gone), so its seed 72-74 / s0vg queue keeps those GPUs. Shared lock ana/cn/locks/gpu<G>.lock as before. Log pb/logs/pbh.log,
# stop pb/STOP_PBH, then rreport per arms file and pbh_summary.py (pb/pbh_summary.md).
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24
STOPF=pb/STOP_PBH; LG=$W/pb/logs/pbh.log
G=4; PORT=18561
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
if [ -e pb/locks/pbh.pid ] && kill -0 "$(cat pb/locks/pbh.pid)" 2> /dev/null; then say "pbh already running"; exit 0; fi
echo $$ > pb/locks/pbh.pid
mkdir -p pb/locks/pbh_jobs pb/locks/pbh_tries
NEED=22900
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
EXPS="s0nm64gnxbhp:skiphdr:0 s0nm64gnxb15wp:precall:0 s0nm64gnxb15hp:skiphdr:0 s0nm64gnxb20wp:precall:0"
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f4)_s$(echo $1 | cut -d: -f5)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/pbh_tries/$(key $1) 2> /dev/null || echo 0; }
live() {
  local OUT=$(key $1)_$LANE p
  for p in $(pgrep -f "[p]b_serve_v4.py"); do
    tr '\0' '\n' < /proc/$p/environ 2> /dev/null | grep -q -x "PB_TAG=replay_$OUT" && return 0
  done
  pgrep -f "[p]b_replay.py .*--out $OUT " > /dev/null
}
pbv_over() { grep -q -E "PBV_DONE|pbv: replays left" pb/logs/pbv.log 2> /dev/null && return 0; [ -e pb/locks/pbv.pid ] && kill -0 "$(cat pb/locks/pbv.pid)" 2> /dev/null && return 1; return 0; }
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
    flock -u 8; exec 8>&-; rmdir pb/locks/pbh_jobs/$K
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
    echo $(( $(tries $j) + 1 )) > pb/locks/pbh_tries/$K
    rmdir pb/locks/pbh_jobs/$K
    say "lane GPU $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {
  G=$1; PORT=$2
  if [ $G -ge 4 ]; then
    say "lane GPU $G:$PORT waits for the pbv runner of the other session"
    until pbv_over; do stop; alldone && return 0; sleep 60; done
  fi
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
      mkdir pb/locks/pbh_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
say "pbh lanes start (GPUs 1, 2 now; 4, 5 after the pbv runner; shared GPU lock)"
lane 1 18571 &
lane 2 18572 &
sleep 20
lane 4 18573 &
lane 5 18575 &
sleep 20
lane 4 18574 &
lane 5 18576 &
wait
stop
alldone || { say "pbh: replays left after 3 tries, stop before the summary"; exit 5; }
say "all 16 replays done"
for E in s0nm64gnxbhp s0nm64gnxb15wp s0nm64gnxb15hp s0nm64gnxb20wp; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
$HPY pbh_summary.py > /dev/null 2>> $LG
say "summary written: pb/pbh_summary.md"
say "PBH_DONE"
