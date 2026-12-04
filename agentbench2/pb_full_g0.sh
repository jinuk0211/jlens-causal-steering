#!/bin/bash
# E20 (PB_PLAN.md 12-01 13:2x): full episodes under E18's edit (arms_s0nm64f.json, H1024 only, site prename, pb_serve_v4.py), lane a6000
# screen tasks, GPU 0: set fold 0 on fold-1 tasks, set fold 1 on fold-0 tasks; then ab_pb.py report s0nm64f. Stop file pb/STOP_G0.
G=0; LANE=a6000; PORT=${PB_G0_PORT:-18304}; W=${PB_G0_W:-8}
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=${PB_G0_MEM:-0.45}
STOPF=pb/STOP_G0; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_full_s0nm64f.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=1,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "full s0nm64f start"
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0nm64f.json'))['cats']))")
PB_SUBSET=screen serve_run H1024 arms_s0nm64f.json prename 0 1 s0nm64f_H1024_s0_$LANE "$CT" s0nm64f_H1024_s0_${LANE}_screen
PB_SUBSET=screen serve_run H1024 arms_s0nm64f.json prename 1 0 s0nm64f_H1024_s1_$LANE "$CT" s0nm64f_H1024_s1_${LANE}_screen
$HPY ab_pb.py report s0nm64f > /dev/null 2>> $LG
touch pb/G0DONE_s0nm64f
say "full s0nm64f exit"
