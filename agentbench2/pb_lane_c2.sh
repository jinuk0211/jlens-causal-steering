#!/bin/bash
# E11 (PB_PLAN.md 11-30 12:1x): CAUSAL-2 band edit (attention output L16-20) on step-0 units, GPU 1, lane a5000 units.
# base_r reused from E3r (s0r, A5000); H1024 and rH1024 of pb/arms_s0ac2.json, set fold 0 then 1; rreport s0ac2. Stop file pb/STOP_C2.
G=1; LANE=a5000; PORT=18302; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v3.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP_C2; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_c2.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
say "lane_c2 start"
for SF in 0 1; do
  f=pb/replay/s0r_base_r_s${SF}_$LANE.jsonl; N=pb/replay/s0ac2_base_r_s${SF}_$LANE.jsonl
  [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
done
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0ac2.json'))['cats']))")
for SF in 0 1; do
  replay_run H1024 H1024 arms_s0ac2.json decode $SF s0ac2 "$CT"
  replay_run rH1024 rH1024 arms_s0ac2.json decode $SF s0ac2 "$CT"
  say "E11 set fold $SF done"
done
$HPY ab_pb.py rreport s0ac2 > /dev/null 2>> $LG
say "lane_c2 exit"
