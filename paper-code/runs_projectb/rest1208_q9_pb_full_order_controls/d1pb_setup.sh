#!/bin/bash
B=/home/project-b/LJW/agentbench2; R=$B/rest1208
cd $R
sed -i 's#^PROJECTB_GPUS = {"1": "bf42d0ab"}#PROJECTB_GPUS = {"1": "bf42d0ab", "2": "4c593ff4"}#' d1ana/ab_core.py
grep -n -o '^PROJECTB_GPUS = {[^}]*}' d1ana/ab_core.py
F=g1_chain.sh
for p in $(ps -eo pid,args | awk -v f="$F" 'index($0, "bash " f) && !index($0, "awk") {print $1}'); do kill $p; echo "killed $p"; done
bash -n g1_chain_new.sh && bash -n d1_lane_pb.sh && mv g1_chain_new.sh $F && chmod +x $F d1_lane_pb.sh
nohup setsid bash $F > /dev/null 2>&1 < /dev/null &
nohup setsid bash d1_lane_pb.sh 2 > /dev/null 2>&1 < /dev/null &
sleep 3
tail -1 g1_chain.log; tail -3 d1_lane_pb.log
