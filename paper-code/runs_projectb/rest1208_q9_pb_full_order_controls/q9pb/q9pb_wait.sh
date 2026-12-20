#!/bin/bash
# rest1208 17:5x: start q9pb_lane.sh on GPU G once D1 is fully claimed and this GPU's D1 lane (and, for GPU 1, A) has finished.
B=/home/project-b/LJW/agentbench2; R=$B/rest1208; G=$1
echo "$(date '+%F %T') g$G waiter start pid $$" >> $R/q9pb/lane_q9pb.log
while true; do
  [ -f $R/q9pb/STOP ] && exit 0
  n=$(ls $R/d1claim 2>/dev/null | wc -l)
  busy=0
  pgrep -f "d1_lane_pb.s[h] $G" > /dev/null && busy=1
  if [ $G = 1 ]; then
    [ -f $B/ana/pb/G1DONE_s0nm64fr ] || busy=1
    pgrep -f "pb_full_g1[r]" > /dev/null && busy=1
    pgrep -f "g1_chai[n].sh" > /dev/null && busy=1
  fi
  [ $busy = 0 ] && [ "$n" -ge 12 ] && break
  sleep 60
done
echo "$(date '+%F %T') g$G waiter: GPU free, starting q9pb lane" >> $R/q9pb/lane_q9pb.log
exec bash $R/q9pb/q9pb_lane.sh $G
