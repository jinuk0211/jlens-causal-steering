#!/bin/bash
# pbsw_one (12-11 21:2x): run the one pbsw replay that stalled twice on GPU 5 (g4 s0nm256g rH1024 set fold 1: generation fell to
# ~1 token/s two minutes after start, both tries) on another A6000 (GPUs 0, 3, 4), same settings as pbsw.sh runpb. The pbsw lane on
# GPU 5 was stopped and its claim dir is kept, so pbsw lanes skip this job; pbsw finishes (rreport, PBSW_DONE) once its DONE exists.
# usage: bash pbsw_one.sh JOB PORT   (JOB as in pbsw.sh, e.g. g4:s0nm256g:rH1024:1::0). Log rb/pbsw/logs/lanes.log (tag pbsw_one).
B=/home/project-b/LJW/agentbench2
R=$B/rb/pbsw
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$R/logs/lanes.log
LANE=a6000
JOB=$1; PORT=$2
say() { echo "$(date '+%F %T') pbsw_one gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
wdir() { case $1 in q4) echo $B/ana ;; q9) echo $B/pb9/ana ;; g4) echo $B/pbg/ana ;; esac; }
tree_env() {
  case $1 in
    q4) export PB_SERVER=pb_serve_v4.py PB_WORKERS=16 PB_NSEQ=16 ;;
    q9) local W=$B/pb9/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=32 PB_NSEQ=32 ;;
    g4) local W=$B/pbg/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 AB_PLATFORM=pbg AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c ;;
  esac
}
runpb() {
  local T EXP ARM SF MODE MAX
  IFS=: read T EXP ARM SF MODE MAX <<< "$1"
  tree_env $T
  cd $(wdir $T)
  STOPF=$R/STOP
  source $(wdir $T)/pb_lib.sh
  tree_env $T
  cd $(wdir $T)
  export AB_FORBIDDEN_GPUS=1,2,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
  guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
  [ $T = g4 ] && export PB_PRENAME_MODE=$MODE PB_PRENAME_MAX=$MAX
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$T $EXP $ARM s$SF done"
}
IFS=: read T EXP ARM SF _ <<< "$JOB"
DONEF=$(wdir $T)/pb/replay/${EXP}_${ARM}_s${SF}_$LANE.DONE
say "start: $JOB, port $PORT, waiting for 22900 MiB on GPU 0, 3 or 4"
for try in 1 2; do
  [ -e $DONEF ] && break
  while :; do
    [ -e $R/STOP ] && { say STOP; exit 0; }
    for G in 0 3 4; do
      exec 8> $B/ana/cn/locks/gpu$G.lock
      flock 8
      if [ "$(free_mb $G)" -ge 22900 ] && AB_FORBIDDEN_GPUS=1,2,5 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then break 2; fi
      flock -u 8; exec 8>&-
    done
    sleep 30
  done
  export PB_MEM=0.460
  say "try $try: start $JOB (free $(free_mb $G) MiB)"
  ( runpb $JOB ) &
  jp=$!
  for i in $(seq 1 120); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $jp 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  wait $jp
  say "try $try: rc $?, DONE $([ -e $DONEF ] && echo yes || echo no)"
done
[ -e $DONEF ] && say "PBSW_ONE_DONE $JOB" || say "PBSW_ONE_FAILED $JOB"
