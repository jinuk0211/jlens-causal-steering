#!/bin/bash
# rest1208: marker files for other sessions. REST1208_FREE_g<G> when no rest1208 lane uses GPU G; REST1208_GPU_DONE when none is left.
R=/home/project-b/LJW/agentbench2/rest1208
while true; do
  left=0
  for G in 1 2 3 4 5; do
    busy=0
    for p in $(ps -eo pid,args | awk -v g=" $G" 'index($0, "q9pb2_lane.sh" g) || index($0, "q9pb3_lane.sh" g) || index($0, "q9pb3_wait.sh" g) || index($0, "d1_lane_pb.sh" g) {print $1}'); do busy=1; done
    if [ $busy = 0 ]; then [ -f $R/REST1208_FREE_g$G ] || date '+%F %T' > $R/REST1208_FREE_g$G; else left=1; rm -f $R/REST1208_FREE_g$G; fi
  done
  if [ $left = 0 ]; then date '+%F %T' > $R/REST1208_GPU_DONE; exit 0; fi
  sleep 60
done
