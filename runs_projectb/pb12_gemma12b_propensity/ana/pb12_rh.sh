#!/bin/bash
# User 12-04 15:5x: H1024 stopped after the collapse (every H unit looped to the token cap, no tool call), rH1024 only, no confirmation
# lane. Waits for pb12_chain.sh to exit and GPUs 4, 5 to be idle; rH1024 set fold 0 on GPU 4, set fold 1 on GPU 5; rreport s0nm64t
# (units complete in every arm = the H units done before the stop); then pbc/CONF_DONE (the gate of the scaling lanes on GPUs 4, 5).
W=/home/project-b/LJW/agentbench2/pb12/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
LANE=a6000; STOPF=pb/STOP_RH; LG=$W/pb/logs/chaint.log
G=4; PORT=18501
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pb12 AB_MODEL=$PB_MODEL AB_REV=$PB_REV
EXP=s0nm64t; AF=arms_$EXP.json
while pgrep -f "[p]b12_chain.sh" > /dev/null; do sleep 10; done
uuid() { nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1; }
until [ -z "$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -e "$(uuid 4)" -e "$(uuid 5)")" ]; do stop; sleep 15; done
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
say "rH only (user 12-04 15:5x: H stopped after the collapse, no confirmation lane); H rows kept: $(wc -l < pb/replay/${EXP}_H1024_s0_$LANE.jsonl) + $(wc -l < pb/replay/${EXP}_H1024_s1_$LANE.jsonl)"
for SF in 0 1; do
  ( G=$((SF + 4)); PORT=$((18501 + SF)); replay_run rH1024 rH1024 $AF prename $SF $EXP "$CT"; say "rH set fold $SF done" ) &
done
wait
for SF in 0 1; do [ -e pb/replay/${EXP}_rH1024_s${SF}_$LANE.DONE ] || { say "rH set fold $SF missing"; exit 5; }; done
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch pb/CHAINT_DONE
say "dev done (H partial): $(grep pooled pb/rreport_$EXP.md)"
mkdir -p pbc
echo "12B PB: no confirmation lane (user 12-04 15:5x, H collapsed on dev); GPUs 4, 5 released $(date '+%F %T')" > pbc/CONF_DONE
say "pbc/CONF_DONE written: GPUs 4, 5 released to the scaling lanes"
