#!/bin/bash
# Last replay of the window ablation (s0nm64gwn rH1024 s1), 12-04 21:4x. Lane 1 of pbw_lanes2.sh waited behind a cn2 job on GPU 1 (about
# 1 h). This helper holds the shared locks of GPU 1 and 2 and runs the job on whichever GPU frees first; the other lock is released at
# once, the used one when the server answers. 3 tries. The claim dir stays, so the lanes of pbw_lanes2.sh skip the job.
LANE=a6000
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP_PBW2; LG=$W/pb/logs/pbw.log
G=1; PORT=18546
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
NEED=22900
J=s0nm64gwn:callname:0:rH1024:1
K=s0nm64gwn_rH1024_s1; OUT=${K}_$LANE
job() {
  local EXP MODE MAX ARM SF
  IFS=: read EXP MODE MAX ARM SF <<< "$1"
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  export PB_PRENAME_MODE=$MODE PB_PRENAME_MAX=$MAX
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$EXP $ARM s$SF done, stats: $(grep '^{"arm"' pb/logs/serve_replay_${EXP}_${ARM}_s${SF}_$LANE.log | tail -1 | grep -o -E '"(prename_reqs|prename_stops|prename_cap_stops|prename_armed)": [0-9]+|"prename": [0-9]+' | tr '\n' ' ')"
}
for try in 1 2 3; do
  [ -e pb/replay/$OUT.DONE ] && break
  exec 8> $B/ana/cn/locks/gpu1.lock
  exec 6> $B/ana/cn/locks/gpu2.lock
  h1=0; h2=0; G=""
  say "last: waiting for GPU 1 or 2 (try $try)"
  while [ -z "$G" ]; do
    stop
    [ $h1 = 0 ] && flock -n 8 && h1=1
    [ $h2 = 0 ] && flock -n 6 && h2=1
    if [ $h1 = 1 ] && [ "$(free_mb 1)" -ge $NEED ]; then G=1
    elif [ $h2 = 1 ] && [ "$(free_mb 2)" -ge $NEED ]; then G=2
    else sleep 10; fi
  done
  if [ $G = 1 ]; then flock -u 6 2> /dev/null; exec 6>&-; else flock -u 8 2> /dev/null; exec 8>&-; fi
  PORT=$((18545 + G))
  say "last: start $K on GPU $G (free $(free_mb $G) MiB, try $try)"
  ( job $J ) &
  jp=$!
  for i in $(seq 1 72); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $jp 2> /dev/null || break
    sleep 5
  done
  flock -u 8 2> /dev/null; flock -u 6 2> /dev/null; exec 8>&- 6>&-
  wait $jp
  [ -e pb/replay/$OUT.DONE ] && { say "last: $K finished on GPU $G"; break; }
  say "last: $K FAILED on GPU $G (try $try)"
  sleep 30
done
