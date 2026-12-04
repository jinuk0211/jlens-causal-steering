#!/bin/bash
# E7b set fold 0 (PB_PLAN.md 11-29 02:1x): bash pb_lane_7b.sh GPU LANE PORT WORKERS
# base_r reused from E7 (multim) set fold 0; H1024 and rH1024 of pb/arms_multib.json with pb_serve_v2.py (PB_EDITPOS multi);
# rreport multib when both lanes are done. Stop file pb/STOP3.
G=$1; LANE=$2; PORT=$3; W=$4
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v2.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_7b_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "lane_7b start"
f=pb/replay/multim_base_r_s0_$LANE.jsonl; N=pb/replay/multib_base_r_s0_$LANE.jsonl
[ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_multib.json'))['cats']))")
replay_run H1024 H1024 arms_multib.json multi 0 multib "$CT"
replay_run rH1024 rH1024 arms_multib.json multi 0 multib "$CT"
touch pb/S0DONE_multib_$LANE
say "E7b set fold 0 done"
until [ -e pb/S0DONE_multib_a6000 ] && [ -e pb/S0DONE_multib_a5000 ]; do [ -e $STOPF ] && exit 0; sleep 20; done
if mkdir pb/locks/rreport_multib 2> /dev/null; then $HPY ab_pb.py rreport multib > /dev/null 2>> $LG; touch pb/RREPORT_multib; fi
say "lane_7b exit"
