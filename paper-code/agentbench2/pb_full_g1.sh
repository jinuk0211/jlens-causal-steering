#!/bin/bash
# E20 second half on GPU 1 (PB_PLAN.md 12-01 17:5x): set fold 1 on fold-0 lane-a6000 screen tasks, same output file as pb_full_g0.sh
# would use, own done key; then waits for GPU 0's half (pb/G0DONE_s0nm64f), reruns ab_pb.py report s0nm64f and touches pb/E20DONE.
G=1; LANE=a6000; PORT=18305; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP_G0; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_full_s0nm64f_g1.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "full s0nm64f second half start (GPU 1)"
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0nm64f.json'))['cats']))")
PB_SUBSET=screen serve_run H1024 arms_s0nm64f.json prename 1 0 s0nm64f_H1024_s1_$LANE "$CT" s0nm64f_H1024_s1_${LANE}_screen_g1
touch pb/G1DONE_s0nm64f
say "second half done; waiting for GPU 0's half"
until [ -e pb/G0DONE_s0nm64f ]; do [ -e $STOPF ] && exit 0; sleep 60; done
$HPY ab_pb.py report s0nm64f > /dev/null 2>> $LG
touch pb/E20DONE
say "E20 report written (both halves)"
