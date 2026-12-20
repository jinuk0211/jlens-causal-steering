#!/bin/bash
# E5v before E8 replay (PB_PLAN.md 11-28 23:4x): bash pb_lane_v.sh GPU LANE SHARD PORT WORKERS LANE_FINAL_PID
# Waits for this lane's E8 capture shard (pb/CAP_s0a_<SHARD>), stops pb_lane_final.sh (its pb_chain3p.sh child keeps running the E8
# barrier and select), replays pdecv set fold 0 (H1024, rH1024; base_r reused from pdecr, same eager engine and units), waits for the
# E8 select, builds the E8 arms once under a lock, and replays s0ar (both set folds). pb_serve_v2.py throughout. Stop file pb/STOP3.
G=$1; LANE=$2; SH=$3; PORT=$4; W=$5; LF=$6
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/CAP_s0a_$SH ]; do [ -e pb/STOP3 ] && exit 0; sleep 15; done
CH=$(ps -o pid= --ppid $LF | tr -d " " | tr "\n" " ")
kill $LF 2>/dev/null
echo "$(date "+%F %T") lane_v $LANE: E8 shard $SH captured; stopped lane_final $LF (children $CH keep running); E5v set fold 0 next" >> pb/logs/chain_next.log
for f in pb/replay/pdecr_base_r_s0_$LANE.jsonl; do N=pb/replay/pdecv_base_r_s0_$LANE.jsonl; [ -e "${f%.jsonl}.DONE" ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE && echo "$(date "+%F %T") lane_v $LANE: reused $f as $N" >> pb/logs/chain_next.log; done
export PB_SERVER=pb_serve_v2.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_v_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/arms_pdecv.json'))['cats']))")
replay_run H1024 H1024 arms_pdecv.json tcp 0 pdecv "$CT"
replay_run rH1024 rH1024 arms_pdecv.json tcp 0 pdecv "$CT"
touch pb/S0DONE_pdecv_$LANE
echo "$(date "+%F %T") lane_v $LANE: E5v set fold 0 done" >> pb/logs/chain_next.log
until [ -e pb/SELECT_s0a ] || [ -e pb/SELECT_s0a_FAIL ]; do sleep 20; done
[ -e pb/SELECT_s0a_FAIL ] && { echo "$(date "+%F %T") lane_v $LANE: E8 select failed" >> pb/logs/chain_next.log; exit 8; }
if mkdir pb/locks/armsr_s0ar 2> /dev/null; then $HPY ab_pb.py armsr s0a >> pb/logs/chain_next.log 2>&1; touch pb/ARMSR_s0ar; fi
until [ -e pb/ARMSR_s0ar ]; do sleep 10; done
echo "$(date "+%F %T") lane_v $LANE: E8 replay" >> pb/logs/chain_next.log
bash pb_replay_only.sh $G $LANE $PORT s0ar > /dev/null 2>&1 < /dev/null
echo "$(date "+%F %T") lane_v $LANE: exit" >> pb/logs/chain_next.log
