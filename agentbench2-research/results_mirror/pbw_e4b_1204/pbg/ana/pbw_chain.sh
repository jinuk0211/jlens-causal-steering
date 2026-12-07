#!/bin/bash
# Window ablation on Gemma-4-E4B-it (user 12-04 18:5x: test the 12B collapse hypotheses on E4B; arms from the other session's note:
# closed window like AM, AM energy, the call-writing moment). Waits until GPUs 4 and 5 have no scaling lane (cn_lane.sh 4|5) and no compute
# process for 3 checks a minute apart (user: wait for GPUs 4, 5). Then dev replays H1024 and rH1024 of four arms files (registered E18
# sets and radd unchanged; set fold 0 on GPU 4, set fold 1 on GPU 5), in this order:
#   s0nm64gd50w64  x0.5 (sum d^2 0.08 = AM), prename at most 64 decode rows (PB_PRENAME_MAX=64)
#   s0nm64gd50wn   x0.5, only from the generated <|tool_call> to the end of the name (PB_PRENAME_MODE=callname)
#   s0nm64gw64     x1, at most 64 decode rows
#   s0nm64gwn      x1, call tokens only
# base_r = the s0nm64g base rows (linked). rreport each; pbw_summary.py; then pbw_norm.py (4B, E4B on GPU 4; 9B, 12B on GPU 5).
# Log pb/logs/pbw.log. Stop: pb/STOP_PBW.
LANE=a6000
W=/home/project-b/LJW/agentbench2/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP_PBW; LG=$W/pb/logs/pbw.log
G=4; PORT=18521
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
exec 9> pb/locks/pbw.lock
flock -n 9 || { say "pbw lock held"; exit 0; }
uuid() { nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1; }
busy45() {
  pgrep -f "[c]n_lane.sh [45] " > /dev/null && return 0
  nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q -e "$(uuid 4)" -e "$(uuid 5)"
}
say "pbw start: waiting for GPUs 4, 5 (no scaling lane, no process for 3 minutes)"
n=0
while [ $n -lt 3 ]; do stop; if busy45; then n=0; else n=$((n + 1)); fi; sleep 60; done
say "GPUs 4, 5 free"
guard() {
  if nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$(uuid $G)"; then say "GPU $G has a process, stopping"; exit 3; fi
  bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }
}
run_exp() {  # run_exp EXP MODE MAX SF
  local EXP=$1 SF=$4
  export PB_PRENAME_MODE=$2 PB_PRENAME_MAX=$3
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  replay_run H1024 H1024 $AF prename $SF $EXP "$CT"
  say "$EXP H1024 s$SF stats: $(grep '^{"arm"' pb/logs/serve_replay_${EXP}_H1024_s${SF}_$LANE.log | tail -1 | grep -o -E '"(prename_reqs|prename_stops|prename_cap_stops|prename_armed)": [0-9]+|"prename": [0-9]+' | tr '\n' ' ')"
  replay_run rH1024 rH1024 $AF prename $SF $EXP "$CT"
}
for SF in 0 1; do
  (
    G=$((SF + 4)); PORT=$((18521 + SF))
    run_exp s0nm64gd50w64 "" 64 $SF
    run_exp s0nm64gd50wn callname 0 $SF
    run_exp s0nm64gw64 "" 64 $SF
    run_exp s0nm64gwn callname 0 $SF
    say "set fold $SF replays done"
  ) &
done
wait
for E in s0nm64gd50w64 s0nm64gd50wn s0nm64gw64 s0nm64gwn; do
  ok=1
  for SF in 0 1; do for R in H1024 rH1024; do [ -e pb/replay/${E}_${R}_s${SF}_$LANE.DONE ] || ok=0; done; done
  if [ $ok = 1 ]; then $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "rreport $E: $(grep pooled pb/rreport_$E.md)"; else say "$E incomplete"; fi
done
$HPY pbw_summary.py > /dev/null 2>> $LG
say "summary written: pb/pbw_summary.md"
( G=4; guard; CUDA_VISIBLE_DEVICES=4 $HPY -u pbw_norm.py 4B >> pb/logs/norm.log 2>&1; CUDA_VISIBLE_DEVICES=4 $HPY -u pbw_norm.py E4B >> pb/logs/norm.log 2>&1 ) &
( G=5; guard; CUDA_VISIBLE_DEVICES=5 $HPY -u pbw_norm.py 9B >> pb/logs/norm.log 2>&1; CUDA_VISIBLE_DEVICES=5 $HPY -u pbw_norm.py 12B >> pb/logs/norm.log 2>&1 ) &
wait
say "norms: $(grep SUMMARY pb/logs/norm.log | cut -c1-400 | tr '\n' ' ')"
say "PBW_DONE"
