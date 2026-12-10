#!/bin/bash
# E9 set fold 0 after this lane's E7b (PB_PLAN.md 11-29 02:4x): bash pb_lane_9.sh GPU LANE PORT WORKERS
# base_r reused from E7 (multim) set fold 0; H1024 and rH1024 of pb/arms_multis.json (op shift) with pb_serve_v3.py (PB_EDITPOS multi);
# rreport multis when both lanes are done. Stop file pb/STOP3.
G=$1; LANE=$2; PORT=$3; W=$4
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/S0DONE_multib_$LANE ]; do [ -e pb/STOP3 ] && exit 0; sleep 10; done
sleep 15
export PB_SERVER=pb_serve_v3.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_9_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "lane_9 start"
f=pb/replay/multim_base_r_s0_$LANE.jsonl; N=pb/replay/multis_base_r_s0_$LANE.jsonl
[ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_multis.json'))['cats']))")
replay_run H1024 H1024 arms_multis.json multi 0 multis "$CT"
replay_run rH1024 rH1024 arms_multis.json multi 0 multis "$CT"
touch pb/S0DONE_multis_$LANE
say "E9 set fold 0 done"
until [ -e pb/S0DONE_multis_a6000 ] && [ -e pb/S0DONE_multis_a5000 ]; do [ -e $STOPF ] && exit 0; sleep 20; done
if mkdir pb/locks/rreport_multis 2> /dev/null; then $HPY ab_pb.py rreport multis > /dev/null 2>> $LG; touch pb/RREPORT_multis; fi
say "lane_9 exit"
