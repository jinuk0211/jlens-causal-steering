#!/bin/bash
# E13 (PB_PLAN.md 11-30 15:0x): AM vio8 recipe on step-0 units (add 0.1 x resnorm / ||w|| over the decision span, site prename),
# GPU 1, lane a5000 units; base_r reused from E3r (s0r, A5000); H1024 (vio8) and rH1024 (random 8), set fold 0 then 1; rreport s0vio.
G=1; LANE=a5000; PORT=18302; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP_VIO; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_vio.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
say "lane_vio start"
for SF in 0 1; do
  f=pb/replay/s0r_base_r_s${SF}_$LANE.jsonl; N=pb/replay/s0vio_base_r_s${SF}_$LANE.jsonl
  [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
done
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0vio.json'))['cats']))")
for SF in 0 1; do
  replay_run H1024 H1024 arms_s0vio.json prename $SF s0vio "$CT"
  replay_run rH1024 rH1024 arms_s0vio.json prename $SF s0vio "$CT"
  say "E13 set fold $SF done"
done
$HPY ab_pb.py rreport s0vio > /dev/null 2>> $LG
say "lane_vio exit"
