#!/bin/bash
# Window ablation, second runner (12-04 19:5x). The cn2 lanes of another session (user: GPUs 1-5 shared evenly) also start jobs on GPUs 1, 2,
# 4, 5; pbw_lanes.sh did not take their GPU lock and two starts collided (19:54 GPU 1, 19:56 GPU 2). Same 16 replays as pbw_lanes.sh.
# Lanes on GPU 1, 2, 4, 5 take the shared lock ana/cn/locks/gpu<G>.lock, wait until the replay server's memory is free, check gpu_guard2,
# start the server and keep the lock until it answers. A job is free when it has no DONE, no live server or replay process (any runner),
# and no claim here; a failed job goes back (3 tries). Lanes on the A6000s (4, 5) claim a job only when the memory is free now and give
# it back if it is not free again within 5 min of taking the lock. Then rreport x4, pbw_summary.py, norms (same lock). Log pb/logs/pbw.log.
# Stop: pb/STOP_PBW2.
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24
STOPF=pb/STOP_PBW2; LG=$W/pb/logs/pbw.log
G=1; PORT=18541
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
if [ -e pb/locks/pbw2.pid ] && kill -0 "$(cat pb/locks/pbw2.pid)" 2> /dev/null; then say "pbw2 already running"; exit 0; fi
echo $$ > pb/locks/pbw2.pid
mkdir -p pb/locks/pbw2_jobs pb/locks/pbw2_tries
NEED=22900
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
EXPS="s0nm64gd50w64::64 s0nm64gd50wn:callname:0 s0nm64gw64::64 s0nm64gwn:callname:0"
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
key() { echo "$(echo $1 | cut -d: -f1)_$(echo $1 | cut -d: -f4)_s$(echo $1 | cut -d: -f5)"; }
done_j() { [ -e pb/replay/$(key $1)_$LANE.DONE ]; }
tries() { cat pb/locks/pbw2_tries/$(key $1) 2> /dev/null || echo 0; }
live() {  # a server (PB_TAG) or replay (--out) of this job is running, from any runner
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
  say "$EXP $ARM s$SF done, stats: $(grep '^{"arm"' pb/logs/serve_replay_${EXP}_${ARM}_s${SF}_$LANE.log | tail -1 | grep -o -E '"(prename_reqs|prename_stops|prename_cap_stops|prename_armed)": [0-9]+|"prename": [0-9]+' | tr '\n' ' ')"
}
run_locked() {  # run_locked JOB on $G:$PORT, claim already taken
  local j=$1 K=$(key $1)
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  local t=0
  until [ "$(free_mb $G)" -ge $NEED ]; do
    [ -e $STOPF ] && break
    if [ $G -ge 3 ] && [ $t -ge 15 ]; then
      flock -u 8; exec 8>&-; rmdir pb/locks/pbw2_jobs/$K
      say "lane2 GPU $G: memory not free within 5 min, $K back to the queue"; sleep 60; return
    fi
    t=$((t + 1)); sleep 20
  done
  if [ -e $STOPF ] || ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-; rmdir pb/locks/pbw2_jobs/$K
    stop; say "lane2 GPU $G: guard2 refused, wait 300 s"; sleep 300; return
  fi
  export PB_MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
  say "lane2 GPU $G: start $K (free $(free_mb $G) MiB, PB_MEM $PB_MEM, try $(tries $j))"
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
    echo $(( $(tries $j) + 1 )) > pb/locks/pbw2_tries/$K
    rmdir pb/locks/pbw2_jobs/$K
    say "lane2 GPU $G: $K FAILED (rc $rc), back to the queue (tries $(tries $j))"
    sleep 30
  fi
}
lane() {  # lane GPU PORT
  G=$1; PORT=$2
  say "lane2 GPU $G up (port $PORT)"
  while :; do
    stop
    alldone && { say "lane2 GPU $G: all done"; return 0; }
    [ "$(left)" = 0 ] && { say "lane2 GPU $G: nothing left to try"; return 0; }
    if [ $G -ge 3 ] && [ "$(free_mb $G)" -lt $NEED ]; then sleep 60; continue; fi
    local pick="" j
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      live $j && continue
      mkdir pb/locks/pbw2_jobs/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then sleep 60; continue; fi
    run_locked $pick
  done
}
norm_on() {  # norm_on KEY DEVS: lock every GPU in DEVS, run, unlock
  local K=$1 D=$2
  say "norm $K on GPU $D"
  CUDA_VISIBLE_DEVICES=$D $HPY -u pbw_norm.py $K >> pb/logs/norm.log 2>&1
  say "norm $K rc $?"
}
norm1() {  # norm1 KEY MB: first GPU of 1 2 4 5 with the lock free, MB free and guard2 ok
  local K=$1 N=$2 g
  while :; do
    stop
    for g in 1 2 4 5; do
      exec 8> $B/ana/cn/locks/gpu$g.lock
      if flock -n 8; then
        if [ "$(free_mb $g)" -ge $N ] && bash $B/ops/gpu_guard2.sh $g >> $LG 2>&1; then
          norm_on $K $g; flock -u 8; exec 8>&-; return
        fi
        flock -u 8
      fi
      exec 8>&-
    done
    sleep 30
  done
}
norm12() {  # 12B: one A6000 with 30 GB free, or a pair (1,2) / (4,5) with 16 GB free on each
  local g a b
  while :; do
    stop
    for g in 4 5; do
      exec 8> $B/ana/cn/locks/gpu$g.lock
      if flock -n 8; then
        if [ "$(free_mb $g)" -ge 30000 ] && bash $B/ops/gpu_guard2.sh $g >> $LG 2>&1; then
          norm_on 12B $g; flock -u 8; exec 8>&-; return
        fi
        flock -u 8
      fi
      exec 8>&-
    done
    for pr in 1,2 4,5; do
      a=${pr%,*}; b=${pr#*,}
      exec 8> $B/ana/cn/locks/gpu$a.lock
      exec 6> $B/ana/cn/locks/gpu$b.lock
      if flock -n 8; then
        if flock -n 6; then
          if [ "$(free_mb $a)" -ge 16000 ] && [ "$(free_mb $b)" -ge 16000 ] && bash $B/ops/gpu_guard2.sh $a >> $LG 2>&1 && bash $B/ops/gpu_guard2.sh $b >> $LG 2>&1; then
            PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True norm_on 12B $pr; flock -u 6; flock -u 8; exec 6>&- 8>&-; return
          fi
          flock -u 6
        fi
        flock -u 8
      fi
      exec 6>&- 8>&-
    done
    sleep 30
  done
}
say "pbw2 lanes start (GPUs 1, 2, 4, 5, shared GPU lock; first runner stopped by pb/STOP_PBW)"
lane 1 18541 &
lane 2 18542 &
lane 4 18544 &
lane 5 18545 &
wait
stop
alldone || { say "pbw2: replays left after 3 tries, stop before the summary"; exit 5; }
touch pb/PBW_ALL_DONE
say "all 16 replays done"
for E in s0nm64gd50w64 s0nm64gd50wn s0nm64gw64 s0nm64gwn; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
$HPY pbw_summary.py > /dev/null 2>> $LG
say "summary written: pb/pbw_summary.md"
norm1 4B 12000
norm1 E4B 19000
norm1 9B 21500
norm12
say "norms: $(grep SUMMARY pb/logs/norm.log | cut -c1-400 | tr '\n' ' ')"
say "PBW_DONE"
