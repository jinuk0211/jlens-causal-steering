#!/bin/bash
# rest1208 A (12-08): E20 full episodes for the registered random arm rH1024 (arms_s0nm64fr.json = arms_s0nm64.json rH1024 sets, E20 recipe:
# pb_serve_v4.py, site prename, op shift, PB_SUBSET=screen, lane a6000 tasks, W=8). GPU 1 (A5000 24 GB; E20 H used 0.45 x 48 GB on GPU 0 and part of
# H s1 ran on GPU 1): PB_MEM 0.9 = the same 21.6 GB. Holds ana/cn/locks/gpu1.lock. Stop file pb/STOP_G1R.
G=1; LANE=a6000; PORT=18311; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
exec 9> cn/locks/gpu1.lock
flock -n 9 || { echo "$(date "+%F %T") gpu1 lock held; exit" >> pb/logs/lane_full_s0nm64fr.log; exit 3; }
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.9
STOPF=pb/STOP_G1R; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_full_s0nm64fr.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "full s0nm64fr (rH1024) start"
CT=$($HPY -c "import json;print(\",\".join(json.load(open(\"pb/arms_s0nm64fr.json\"))[\"cats\"]))")
PB_SUBSET=screen serve_run rH1024 arms_s0nm64fr.json prename 0 1 s0nm64fr_rH1024_s0_$LANE "$CT" s0nm64fr_rH1024_s0_${LANE}_screen
PB_SUBSET=screen serve_run rH1024 arms_s0nm64fr.json prename 1 0 s0nm64fr_rH1024_s1_$LANE "$CT" s0nm64fr_rH1024_s1_${LANE}_screen
$HPY ab_pb.py report s0nm64fr > /dev/null 2>> $LG
touch pb/G1DONE_s0nm64fr
say "full s0nm64fr exit"
