#!/bin/bash
# Final lane plan (PB_PLAN.md 11-28 22:1x): bash pb_lane_final.sh GPU LANE SHARD PORT WORKERS WAIT_DONE KILL_PIDS OTHER_EXP
# 1. waits for pb/replay/<WAIT_DONE>.DONE (this lane's set-fold-0 random arm of its current experiment), stops the lane's current
#    replay chain(s) KILL_PIDS and their children by pid (futility rule: set fold 0 only, as E1, E2, E2r, E4r);
# 2. replays OTHER_EXP set fold 0 on this lane (base_r, H1024, rH1024) with pb_serve_v2.py;
# 3. E8 prep (pb_chain3p.sh s0a) and E8 replay (arms built once under a lock; both set folds; pb_serve_v2.py). Stop file pb/STOP3.
G=$1; LANE=$2; SH=$3; PORT=$4; W=$5; WD=$6; KP="$7"; OX=$8
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/replay/$WD.DONE ]; do [ -e pb/STOP3 ] && exit 0; sleep 20; done
K=""; for P in $KP; do for C in $(ps -o pid= --ppid $P); do K="$K $C $(ps -o pid= --ppid $C | tr "\n" " ")"; done; done
kill $KP 2>/dev/null; sleep 1; kill $K 2>/dev/null; sleep 25
echo "$(date "+%F %T") lane_final $LANE: stopped $KP $K after $WD; set fold 0 of $OX next" >> pb/logs/chain_next.log
export PB_SERVER=pb_serve_v2.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90
STOPF=pb/STOP3; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_final_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
AF=arms_$OX.json; EP=$($HPY -c "import json;print(json.load(open('pb/$AF'))['edit'])"); CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
replay_run base base_r $AF $EP 0 $OX "$CT"
replay_run H1024 H1024 $AF $EP 0 $OX "$CT"
replay_run rH1024 rH1024 $AF $EP 0 $OX "$CT"
touch pb/S0DONE_${OX}_$LANE
echo "$(date "+%F %T") lane_final $LANE: $OX set fold 0 done; E8 prep" >> pb/logs/chain_next.log
PB_WORKERS=$W PB_NSEQ=$W PB_MEM=0.90 bash pb_chain3p.sh $G $LANE $SH 2 $PORT s0a > /dev/null 2>&1 < /dev/null
if mkdir pb/locks/armsr_s0ar 2> /dev/null; then $HPY ab_pb.py armsr s0a >> pb/logs/chain_next.log 2>&1; touch pb/ARMSR_s0ar; fi
until [ -e pb/ARMSR_s0ar ]; do sleep 10; done
echo "$(date "+%F %T") lane_final $LANE: E8 replay" >> pb/logs/chain_next.log
bash pb_replay_only.sh $G $LANE $PORT s0ar > /dev/null 2>&1 < /dev/null
echo "$(date "+%F %T") lane_final $LANE: exit" >> pb/logs/chain_next.log
