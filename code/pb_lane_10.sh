#!/bin/bash
# E10 after this lane's E9 (PB_PLAN.md 11-29 03:1x): bash pb_lane_10.sh GPU LANE PORT WORKERS
# base_r reused from E3r (s0r) both set folds; H1024 and rH1024 of pb/arms_s0s.json (op shift, sites desc + tcp) with pb_serve_v3.py,
# set fold 0 then 1; rreport s0s when both lanes are done. Stop file pb/STOP3.
G=$1; LANE=$2; PORT=$3; W=$4
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/S0DONE_multis_$LANE ]; do [ -e pb/STOP3 ] && exit 0; sleep 10; done
sleep 15
export PB_SERVER=pb_serve_v3.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_10_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "lane_10 start"
for SF in 0 1; do
  f=pb/replay/s0r_base_r_s${SF}_$LANE.jsonl; N=pb/replay/s0s_base_r_s${SF}_$LANE.jsonl
  [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
done
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_s0s.json'))['cats']))")
for SF in 0 1; do
  replay_run H1024 H1024 arms_s0s.json multi $SF s0s "$CT"
  replay_run rH1024 rH1024 arms_s0s.json multi $SF s0s "$CT"
  touch pb/SDONE_s0s_${SF}_$LANE
  say "E10 set fold $SF done"
done
until [ -e pb/SDONE_s0s_1_a6000 ] && [ -e pb/SDONE_s0s_1_a5000 ]; do [ -e $STOPF ] && exit 0; sleep 20; done
if mkdir pb/locks/rreport_s0s 2> /dev/null; then $HPY ab_pb.py rreport s0s > /dev/null 2>> $LG; touch pb/RREPORT_s0s; fi
say "lane_10 exit"
