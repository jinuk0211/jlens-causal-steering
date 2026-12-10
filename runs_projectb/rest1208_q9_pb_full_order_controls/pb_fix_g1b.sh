#!/bin/bash
cd /home/project-b/LJW/agentbench2/rest1208
F=g1_chain.sh
for p in $(ps -eo pid,args | awk -v f="$F" 'index($0, "bash " f) && !index($0, "awk") {print $1}'); do kill $p; echo "killed $p"; done
sleep 1
sed -e "s#AB_SEED_OFF=5040 AB_SEEDS=8 AB_ROWS_SUFFIX=_g1 AB_STEER_ROWS=12#AB_ARMS=viow8_d0.1,pr8a_d0.1,pr8b_d0.1,pr8c_d0.1 AB_SEED_OFF=5032 AB_SEEDS=16 AB_ROWS_SUFFIX=_g1 AB_STEER_ROWS=16#" \
    -e "s#seeds 5040-5047 only (13319 runs 5000-5039, rest1208 15:3x)#seeds 5032-5047 only, 4 arms (vio8 = T9e rows, not rerun; 13319 runs 5000-5031; rest1208 15:5x)#" $F > $F.new
bash -n $F.new && mv $F.new $F && chmod +x $F
grep -n "AB_ARMS" $F | cut -c1-150
nohup setsid bash $F > /dev/null 2>&1 < /dev/null &
sleep 1
tail -1 g1_chain.log
