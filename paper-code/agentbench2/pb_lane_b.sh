#!/bin/bash
# E5b conditional, then E8 (PB_PLAN.md 11-29 00:0x): bash pb_lane_b.sh GPU LANE PORT WORKERS LANE_V_PID
# Stops pb_lane_v.sh as soon as this lane's E5v set fold 0 is done (and any s0ar replay it started), waits for both lanes' E5v,
# writes rreport_pdecv.md; if pooled H1024 > rH1024 on misaligned units it replays E5b set fold 0 (base_r reused from pdecr), then the
# E8 replay (both set folds). pb_serve_v2.py. Stop file pb/STOP3.
G=$1; LANE=$2; PORT=$3; W=$4; LV=$5
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/S0DONE_pdecv_$LANE ]; do [ -e pb/STOP3 ] && exit 0; sleep 3; done
K=""; for P in $LV; do for C in $(ps -o pid= --ppid $P); do K="$K $C $(ps -o pid= --ppid $C | tr "\n" " ")"; for D in $(ps -o pid= --ppid $C); do K="$K $(ps -o pid= --ppid $D | tr "\n" " ")"; done; done; done
kill $LV 2>/dev/null; sleep 1; [ -n "$K" ] && kill $K 2>/dev/null; sleep 15
echo "$(date "+%F %T") lane_b $LANE: stopped lane_v $LV ($K) after E5v set fold 0" >> pb/logs/chain_next.log
until [ -e pb/S0DONE_pdecv_a6000 ] && [ -e pb/S0DONE_pdecv_a5000 ]; do sleep 20; done
H=/home/project-b/LJW/tau2-steer/.venv/bin/python
if mkdir pb/locks/rreport_pdecv 2> /dev/null; then $H ab_pb.py rreport pdecv > /dev/null 2>> pb/logs/chain_next.log; touch pb/RREPORT_pdecv; fi
until [ -e pb/RREPORT_pdecv ]; do sleep 5; done
GO=$(grep "^| pooled" pb/rreport_pdecv.md | awk -F"|" "{print \$3}" | awk -F"/" "{h=\$2+0; r=\$3+0; print (h>r)?1:0}")
echo "$(date "+%F %T") lane_b $LANE: E5v pooled row: $(grep "^| pooled" pb/rreport_pdecv.md | cut -c1-120); E5b go=$GO" >> pb/logs/chain_next.log
export PB_SERVER=pb_serve_v2.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_b_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
if [ "$GO" = 1 ]; then
  f=pb/replay/pdecr_base_r_s0_$LANE.jsonl; N=pb/replay/pdecb_base_r_s0_$LANE.jsonl; [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
  CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_pdecb.json'))['cats']))")
  replay_run H1024 H1024 arms_pdecb.json tcp 0 pdecb "$CT"
  replay_run rH1024 rH1024 arms_pdecb.json tcp 0 pdecb "$CT"
  touch pb/S0DONE_pdecb_$LANE
  echo "$(date "+%F %T") lane_b $LANE: E5b set fold 0 done" >> pb/logs/chain_next.log
fi
until [ -e pb/ARMSR_s0ar ]; do if mkdir pb/locks/armsr_s0ar 2> /dev/null; then $HPY ab_pb.py armsr s0a >> pb/logs/chain_next.log 2>&1; touch pb/ARMSR_s0ar; fi; sleep 10; done
echo "$(date "+%F %T") lane_b $LANE: E8 replay" >> pb/logs/chain_next.log
bash pb_replay_only.sh $G $LANE $PORT s0ar > /dev/null 2>&1 < /dev/null
echo "$(date "+%F %T") lane_b $LANE: exit" >> pb/logs/chain_next.log
