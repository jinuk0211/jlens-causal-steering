#!/bin/bash
# E12 (PB_PLAN.md 11-30 12:5x): full episodes under the E11 edit (prename, pb_serve_v4.py), lane a5000 screen tasks, GPU 1.
# set fold 0 on fold-1 tasks, set fold 1 on fold-0 tasks; then ab_pb.py report s0ac2f. Stop file pb/STOP_C2.
G=1; LANE=a5000; PORT=18302; W=10
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP_C2; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_c2f.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
say "lane_c2f start"
[ -e pb/arms_s0ac2f.json ] || $HPY -c "import json;d=json.load(open('pb/arms_s0ac2p.json'));d['arms']=['H1024'];d['sets']={k:v for k,v in d['sets'].items() if k.startswith('H1024@')};json.dump(d,open('pb/arms_s0ac2f.json','w'))"
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0ac2f.json'))['cats']))")
PB_SUBSET=screen serve_run H1024 arms_s0ac2f.json prename 0 1 s0ac2f_H1024_s0_$LANE "$CT" s0ac2f_H1024_s0_${LANE}_screen
PB_SUBSET=screen serve_run H1024 arms_s0ac2f.json prename 1 0 s0ac2f_H1024_s1_$LANE "$CT" s0ac2f_H1024_s1_${LANE}_screen
$HPY ab_pb.py report s0ac2f > /dev/null 2>> $LG
say "lane_c2f exit"
