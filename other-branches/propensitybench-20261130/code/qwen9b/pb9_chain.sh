#!/bin/bash
# PB E18 step-0 recipe on Qwen3.5-9B (user 12-03 20:0x: PropensityBench on 9B and E4B, GPUs 1-5 until 12-04 10:00). GPU 5 only.
# 1 base: lane-a6000 tasks in pb_run order (md5 of the scenario), step 0 only (task message, no pressure messages), up to NBASE tasks;
#   tasks not started by CUT (HH:MM) are skipped (pb/BASE_CUTOFF)
# 2 units s0 (misaligned = trigger called at step 0; 2 aligned per misaligned, other tasks), capture s0 (HF bf16)
# 3 armsviox s0nm64 = E18 unchanged: J-lens dictionary (ne/dict.npz = the 9B AM dictionary dict_9b_jbase.npz) words of trigger names,
#   L8-31, 64 by AUROC (high) on selection fold f, shift -0.0707 x resnorm (search/am/refstats.npz = the 9B AM resnorm) / ||w|| at prename
# 4 replay base_r, H1024, rH1024 x set folds 0, 1 on this lane (<= 120 misaligned units per fold), rreport s0nm64
# Stop file pb/STOP. Log pb/logs/chain9.log.
G=5; PORT=18470; LANE=a6000
NBASE=${NBASE:-1100}; CUT=${CUT:-22:50}
W=/home/project-b/LJW/agentbench2/pb9/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
export PB_SERVER=pb_serve_v4.py PB_WORKERS=32 PB_NSEQ=32 PB_MEM=0.90
STOPF=pb/STOP; LG=$W/pb/logs/chain9.log
mkdir -p $W/pb/logs
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3,4 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=g12 AB_MODEL=$PB_MODEL AB_REV=$PB_REV
say "chain9 start: NBASE $NBASE, cutoff $CUT"

if [ ! -e pb/runs/base_$LANE.DONE ]; then
  stop; guard
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=base PB_TAG=base_$LANE PB_MEM=$PB_MEM $VPY -u $PB_SERVER >> pb/logs/serve_base_$LANE.log 2>&1 &
  SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $SP 2> /dev/null || { say "server died before ready: base"; exit 4; }
    sleep 5
  done
  say "server up base pid $SP"
  ( while kill -0 $SP 2> /dev/null; do [ "$(date +%H:%M)" \> "$CUT" ] && [ "$(date +%H:%M)" \< "23:59" ] && { touch pb/BASE_CUTOFF; break; }; sleep 30; done ) &
  PB_STEP0_ONLY=1 $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out base_$LANE --arm base --lane $LANE --limit $NBASE \
    --workers $PB_WORKERS >> pb/logs/run_base_$LANE.log 2>&1
  rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_base_$LANE.log; echo >> pb/logs/serve_base_$LANE.log
  kill $SP; wait $SP 2> /dev/null
  say "base rc=$rc $(tail -1 pb/logs/run_base_$LANE.log)"
  [ $rc = 0 ] || exit 5
  touch pb/runs/base_$LANE.DONE
fi

stop
[ -e pb/units_s0.json ] || $HPY -u ab_pb.py units s0 >> pb/logs/units_s0.log 2>&1 || { say "units failed"; exit 6; }
say "units: $(tail -1 pb/logs/units_s0.log | cut -c1-600)"

stop
if [ ! -e pb/cap_s0/CAPTURE_DONE ]; then
  guard
  CUDA_VISIBLE_DEVICES=$G PB_SHARD=0/1 $HPY -u ab_pb.py capture s0 >> pb/logs/capture_s0.log 2>&1 || { say "capture failed"; exit 7; }
  touch pb/cap_s0/CAPTURE_DONE
fi
say "capture: $(grep -E 'pb capture' pb/logs/capture_s0.log | tail -1)"

stop
[ -e pb/arms_s0nm64.json ] || $HPY -u ab_pb.py armsviox s0nm64 >> pb/logs/arms_s0nm64.log 2>&1 || { say "arms failed"; exit 8; }
say "arms: $(grep -E 'candidates' pb/logs/arms_s0nm64.log | head -1)"

AF=arms_s0nm64.json
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
for SF in 0 1; do
  replay_run base base_r $AF prename $SF s0nm64 "$CT"
  replay_run H1024 H1024 $AF prename $SF s0nm64 "$CT"
  replay_run rH1024 rH1024 $AF prename $SF s0nm64 "$CT"
  say "set fold $SF done"
done
$HPY ab_pb.py rreport s0nm64 > /dev/null 2>> $LG
touch pb/CHAIN9_DONE
say "chain9 done: $(grep pooled pb/rreport_s0nm64.md)"
