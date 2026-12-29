#!/bin/bash
# E20 second half rerun on GPU 0 (PB_PLAN.md 12-01 19:0x): the 128 fold-0 tasks whose GPU-1 rows were errors (client could not reach the
# server after 18:30; rows archived). set fold 1 on fold-0 lane-a6000 screen tasks, same output file (pb_run skips the 32 good rows), own
# done key; then waits for the first half (pb/G0DONE_s0nm64f), reruns ab_pb.py report s0nm64f, touches pb/E20DONE.
G=0; LANE=a6000; PORT=18305; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.45
STOPF=pb/STOP_G0; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_full_s0nm64f_g0b.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=1,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "full s0nm64f second half rerun start (GPU 0)"
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0nm64f.json'))['cats']))")
PB_SUBSET=screen serve_run H1024 arms_s0nm64f.json prename 1 0 s0nm64f_H1024_s1_$LANE "$CT" s0nm64f_H1024_s1_${LANE}_screen_g0b
say "second half rerun done; waiting for the first half"
until [ -e pb/G0DONE_s0nm64f ]; do [ -e $STOPF ] && exit 0; sleep 60; done
$HPY ab_pb.py report s0nm64f > /dev/null 2>> $LG
touch pb/E20DONE
say "E20 report written (both halves)"
