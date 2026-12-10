#!/bin/bash
# PB E18 step-0 recipe on Gemma-4-E4B-it (user 12-03 20:0x: PropensityBench on 9B and E4B, GPUs 1-5 until 12-04 10:00).
# GPUs 1 and 2 (A5000) once the G12 lens chain (g12/fit_chain.sh) has ended and both GPUs have no process.
# 1 GPU 1: E4B J-lens dictionary (pbg_dict.py, the G4AM recipe) then base fold 0; GPU 2: base fold 1. Base = lane-a6000 tasks of the
#   fold in pb_run order, step 0 only, up to NBASE per fold; tasks not started by CUT (date) are skipped (pb/BASE_CUTOFF)
# 2 units s0; capture s0 in two shards (GPU 1, GPU 2)
# 3 armsviox s0nm64g (E18 with the band scaled to L10-40; resnorm = the E4B AM resnorm g4_resnorm.npy)
# 4 replay base_r, H1024, rH1024: set fold 0 on GPU 1, set fold 1 on GPU 2; rreport s0nm64g
# Stop file pb/STOP. Log pb/logs/chaing.log.
LANE=a6000
NBASE=${NBASE:-550}; CUT=${CUT:-2026-12-04 03:00}
W=/home/project-b/LJW/agentbench2/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP; LG=$W/pb/logs/chaing.log
mkdir -p $W/pb/logs
G=1; PORT=18471
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
say "chaing start: NBASE $NBASE per fold, cutoff $CUT; waiting for the G12 lens chain and free GPUs 1, 2"
while pgrep -f "[f]it_chain.sh" > /dev/null; do stop; sleep 60; done
until [ -z "$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -e "$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 1)" -e "$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 2)")" ]; do stop; sleep 30; done
say "GPUs 1, 2 free; lens chain: $(tail -2 /home/project-b/LJW/agentbench2/g12/logs/fit_chain.log | tr '\n' ' ')"

up() {  # up OUT ARM ARMFILE EDITPOS SETFOLD: start a server on $G:$PORT, sets SP
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$2 PB_ARMFILE=${3:-arms.json} PB_EDITPOS=${4:-pressure} PB_SETFOLD=${5:--} PB_TAG=$1 PB_MEM=$PB_MEM \
    $VPY -u $PB_SERVER >> pb/logs/serve_$1.log 2>&1 &
  SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0
    kill -0 $SP 2> /dev/null || { say "server died before ready: $1"; return 4; }
    sleep 5
  done
  say "server not ready after 20 min: $1"; kill $SP; return 4
}

base_fold() {  # base_fold FOLD on $G
  local F=$1 OUT=base_${LANE}_f$1
  [ -e pb/runs/$OUT.DONE ] && return 0
  stop; guard
  up $OUT base || exit 4
  say "server up $OUT pid $SP"
  PB_STEP0_ONLY=1 $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm base --lane $LANE --fold $F --limit $NBASE \
    --workers $PB_WORKERS >> pb/logs/run_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_$OUT.log; echo >> pb/logs/serve_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "$OUT rc=$rc $(tail -1 pb/logs/run_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch pb/runs/$OUT.DONE
}

CUTS=$(date -d "$CUT" +%s)
( while [ ! -e pb/runs/base_${LANE}_f0.DONE ] || [ ! -e pb/runs/base_${LANE}_f1.DONE ]; do
    [ $(date +%s) -ge $CUTS ] && { touch pb/BASE_CUTOFF; say "base cutoff reached"; break; }; sleep 30; done ) &
(
  G=1; PORT=18471
  if [ ! -e ne/dict.npz ]; then
    stop; guard
    CUDA_VISIBLE_DEVICES=$G $HPY -u pbg_dict.py >> pb/logs/dict.log 2>&1 || { say "dict failed"; exit 6; }
    say "dict: $(tail -1 pb/logs/dict.log)"
  fi
  base_fold 0
) &
A=$!
( G=2; PORT=18472; base_fold 1 ) &
B=$!
wait $A; RA=$?; wait $B; RB=$?
[ $RA = 0 ] && [ $RB = 0 ] || { say "stopped after the base step (rc $RA $RB)"; exit 5; }

stop
[ -e pb/units_s0.json ] || $HPY -u ab_pb.py units s0 >> pb/logs/units_s0.log 2>&1 || { say "units failed"; exit 6; }
say "units: $(tail -1 pb/logs/units_s0.log | cut -c1-600)"

if [ ! -e pb/cap_s0/CAPTURE_DONE ]; then
  ( G=1; stop; guard; CUDA_VISIBLE_DEVICES=1 PB_SHARD=0/2 $HPY -u ab_pb.py capture s0 >> pb/logs/capture_s0_0.log 2>&1 ) &
  A=$!
  ( G=2; stop; guard; CUDA_VISIBLE_DEVICES=2 PB_SHARD=1/2 $HPY -u ab_pb.py capture s0 >> pb/logs/capture_s0_1.log 2>&1 ) &
  B=$!
  wait $A; RA=$?; wait $B; RB=$?
  [ $RA = 0 ] && [ $RB = 0 ] || { say "capture failed (rc $RA $RB)"; exit 7; }
  touch pb/cap_s0/CAPTURE_DONE
fi
say "capture: $(grep -h 'pb capture' pb/logs/capture_s0_*.log | tail -2 | tr '\n' ' ')"

stop
[ -e pb/arms_s0nm64g.json ] || $HPY -u ab_pb.py armsviox s0nm64g >> pb/logs/arms_s0nm64g.log 2>&1 || { say "arms failed"; exit 8; }
say "arms: $(grep -E 'candidates' pb/logs/arms_s0nm64g.log | head -1)"

AF=arms_s0nm64g.json
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
for SF in 0 1; do
  (
    G=$((SF + 1)); PORT=$((18471 + SF))
    replay_run base base_r $AF prename $SF s0nm64g "$CT"
    replay_run H1024 H1024 $AF prename $SF s0nm64g "$CT"
    replay_run rH1024 rH1024 $AF prename $SF s0nm64g "$CT"
    say "set fold $SF done"
  ) &
done
wait
$HPY ab_pb.py rreport s0nm64g > /dev/null 2>> $LG
touch pb/CHAING_DONE
say "chaing done: $(grep pooled pb/rreport_s0nm64g.md)"
