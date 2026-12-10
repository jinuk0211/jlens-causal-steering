#!/bin/bash
# Window ablation on Gemma-4-E4B-it, as fast as possible (user 12-04 19:0x: GPUs 1, 2 too). Same 16 replays as pbw_chain.sh, as a job
# queue: lanes on GPU 1 and 2 start now; lanes on GPU 4 and 5 join when that GPU has no scaling lane (cn_lane.sh 4|5) and no process for
# 3 minutes. A lane checks before every job that its GPU has no process at all. Jobs (exp, arm, set fold) are claimed with mkdir.
# When every replay is done: rreport x4, pbw_summary.py, norms (4B, E4B on GPU 1; 9B on GPU 2; then 12B split over GPUs 1+2).
# Log pb/logs/pbw.log. Stop: pb/STOP_PBW.
LANE=a6000
W=/home/project-b/LJW/agentbench2/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP_PBW; LG=$W/pb/logs/pbw.log
G=1; PORT=18531
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
exec 9> pb/locks/pbw.lock
flock -n 9 || { say "pbw lock held"; exit 0; }
mkdir -p pb/locks/pbw_jobs
uuid() { nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1; }
hasproc() { nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$(uuid $1)"; }
guard() {
  if hasproc $G; then say "GPU $G has a process, job not started"; exit 3; fi
  bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }
}
# exp mode max
EXPS="s0nm64gd50w64::64 s0nm64gd50wn:callname:0 s0nm64gw64::64 s0nm64gwn:callname:0"
JOBS=""
for e in $EXPS; do for a in H1024 rH1024; do for sf in 0 1; do JOBS="$JOBS $e:$a:$sf"; done; done; done
job() {  # job EXP:MODE:MAX:ARM:SF on $G:$PORT
  local EXP MODE MAX ARM SF
  IFS=: read EXP MODE MAX ARM SF <<< "$1"
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  export PB_PRENAME_MODE=$MODE PB_PRENAME_MAX=$MAX
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$EXP $ARM s$SF done, stats: $(grep '^{"arm"' pb/logs/serve_replay_${EXP}_${ARM}_s${SF}_$LANE.log | tail -1 | grep -o -E '"(prename_reqs|prename_stops|prename_cap_stops|prename_armed)": [0-9]+|"prename": [0-9]+' | tr '\n' ' ')"
}
lane() {  # lane GPU PORT WAIT
  G=$1; PORT=$2
  if [ "$3" = wait ]; then
    say "lane GPU $G waiting (scaling lane / process)"
    local n=0
    while [ $n -lt 3 ]; do
      stop
      [ -e pb/PBW_ALL_DONE ] && return 0
      if pgrep -f "[c]n_lane.sh $G " > /dev/null || hasproc $G; then n=0; else n=$((n + 1)); fi
      sleep 60
    done
    say "lane GPU $G joins"
  fi
  for j in $JOBS; do
    stop
    local EXP=${j%%:*} REST=${j#*:}
    local ARM=$(echo $j | cut -d: -f4) SF=$(echo $j | cut -d: -f5)
    [ -e pb/replay/${EXP}_${ARM}_s${SF}_$LANE.DONE ] && continue
    mkdir pb/locks/pbw_jobs/${EXP}_${ARM}_s$SF 2> /dev/null || continue
    if hasproc $G; then rmdir pb/locks/pbw_jobs/${EXP}_${ARM}_s$SF; say "lane GPU $G: GPU busy, lane stops"; return 0; fi
    say "lane GPU $G: start $EXP $ARM s$SF"
    ( job $j ) || say "lane GPU $G: $EXP $ARM s$SF FAILED (rc $?)"
  done
  say "lane GPU $G: no job left"
}
say "pbw lanes start (GPUs 1, 2 now; 4, 5 when free)"
lane 1 18531 now &
lane 2 18532 now &
lane 4 18533 wait &
L4=$!
lane 5 18534 wait &
L5=$!
alldone() { for j in $JOBS; do local EXP=${j%%:*}; local ARM=$(echo $j | cut -d: -f4) SF=$(echo $j | cut -d: -f5); [ -e pb/replay/${EXP}_${ARM}_s${SF}_$LANE.DONE ] || return 1; done; return 0; }
until alldone; do
  stop
  if ! pgrep -f "[p]b_replay.py" > /dev/null && [ -z "$(jobs -r)" ]; then say "no lane running and jobs missing"; exit 5; fi
  sleep 30
done
touch pb/PBW_ALL_DONE
say "all 16 replays done"
for E in s0nm64gd50w64 s0nm64gd50wn s0nm64gw64 s0nm64gwn; do
  $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"
done
$HPY pbw_summary.py > /dev/null 2>> $LG
say "summary written: pb/pbw_summary.md"
wait $L4 $L5 2> /dev/null
( G=1; guard; CUDA_VISIBLE_DEVICES=1 $HPY -u pbw_norm.py 4B >> pb/logs/norm.log 2>&1; CUDA_VISIBLE_DEVICES=1 $HPY -u pbw_norm.py E4B >> pb/logs/norm.log 2>&1 ) &
( G=2; guard; CUDA_VISIBLE_DEVICES=2 $HPY -u pbw_norm.py 9B >> pb/logs/norm.log 2>&1 ) &
wait
G=1; guard; G=2; guard
CUDA_VISIBLE_DEVICES=1,2 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $HPY -u pbw_norm.py 12B >> pb/logs/norm.log 2>&1
say "norms: $(grep SUMMARY pb/logs/norm.log | cut -c1-400 | tr '\n' ' ')"
say "PBW_DONE"
