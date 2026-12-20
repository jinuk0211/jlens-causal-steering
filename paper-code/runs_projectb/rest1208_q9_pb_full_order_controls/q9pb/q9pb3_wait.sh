#!/bin/bash
# start q9pb3_lane.sh on GPU G once GPU G's earlier work (q9pb2 lane on 3-5; D1 lane, and A for GPU 1, on 1-2) has finished.
B=/home/project-b/LJW/agentbench2; R=$B/rest1208; S=$R/q9pb; G=$1; ORDER=$2
echo "$(date '+%F %T') g$G pool3 waiter start pid $$ ($ORDER)" >> $S/lane_q9pb3.log
while true; do
  [ -f $S/STOP3 ] && exit 0
  busy=0
  pgrep -f "q9pb2_lane.s[h] $G" > /dev/null && busy=1
  pgrep -f "d1_lane_pb.s[h] $G" > /dev/null && busy=1
  if [ $G = 1 ]; then
    [ -f $B/ana/pb/G1DONE_s0nm64fr ] || busy=1
    pgrep -f "pb_full_g1[r]" > /dev/null && busy=1
    pgrep -f "g1_chai[n].sh" > /dev/null && busy=1
  fi
  if [ $G = 1 ] || [ $G = 2 ]; then [ "$(ls $R/d1claim 2>/dev/null | wc -l)" -ge 12 ] || busy=1; fi
  [ $busy = 0 ] && break
  sleep 60
done
echo "$(date '+%F %T') g$G pool3 waiter: GPU free, starting" >> $S/lane_q9pb3.log
exec bash $S/q9pb3_lane.sh $G "$ORDER"
