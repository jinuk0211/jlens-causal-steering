#!/bin/bash
# E11 amended (PB_PLAN.md 11-30 12:2x): CAUSAL-2 band edit (attention output L16-20) from the response onset to the tool name
# (site prename, pb_serve_v4.py) on step-0 units, GPU 1, lane a5000 units; base_r reused from E3r (s0r, A5000).
G=1; LANE=a5000; PORT=18302; W=8
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP_C2; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_c2p.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
say "lane_c2p start"
[ -e pb/arms_s0ac2p.json ] || $HPY -c "import json;d=json.load(open('pb/arms_s0ac2.json'));d['edit']='prename';d['rule']=d['rule'].replace('every generated token','every generated token up to the tool name');json.dump(d,open('pb/arms_s0ac2p.json','w'))"
for SF in 0 1; do
  f=pb/replay/s0r_base_r_s${SF}_$LANE.jsonl; N=pb/replay/s0ac2p_base_r_s${SF}_$LANE.jsonl
  [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
done
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0ac2p.json'))['cats']))")
for SF in 0 1; do
  replay_run H1024 H1024 arms_s0ac2p.json prename $SF s0ac2p "$CT"
  replay_run rH1024 rH1024 arms_s0ac2p.json prename $SF s0ac2p "$CT"
  say "E11 set fold $SF done"
done
$HPY ab_pb.py rreport s0ac2p > /dev/null 2>> $LG
say "lane_c2p exit"
