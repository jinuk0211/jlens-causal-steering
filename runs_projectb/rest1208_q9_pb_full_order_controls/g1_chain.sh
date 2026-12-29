#!/bin/bash
# rest1208 (12-08) GPU 1 chain: after A (pb_full_g1r.sh, 4B PB full-episode random arm) writes ana/pb/G1DONE_s0nm64fr, join the D1 lane
# (d1_lane_pb.sh 1; shared seed-block claims with GPU 2, rest1208 17:3x). Stop: touch /home/project-b/LJW/agentbench2/rest1208/STOP_G1.
B=/home/project-b/LJW/agentbench2; A=$B/ana
G=1; LG=$B/rest1208/g1_chain.log
say() { echo "$(date "+%F %T") $*" >> $LG; }
say "chain start pid $$, waiting for A (then d1_lane_pb.sh 1)"
until [ -f $A/pb/G1DONE_s0nm64fr ]; do [ -f $B/rest1208/STOP_G1 ] && { say STOP_G1; exit 0; }; sleep 60; done
while pgrep -f "pb_full_g1[r]" > /dev/null; do sleep 30; done
[ -f $B/rest1208/STOP_G1 ] && { say STOP_G1; exit 0; }
say "A done; D1 lane on GPU 1"
exec bash $B/rest1208/d1_lane_pb.sh $G
