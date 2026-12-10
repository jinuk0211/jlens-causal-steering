#!/bin/bash
cd /home/project-b/LJW/agentbench2/rest1208
F=g1_chain.sh
for p in $(ps -eo pid,args | awk -v f="$F" 'index($0, "bash " f) && !index($0, "awk") {print $1}'); do kill $p; echo "killed $p"; done
sleep 1
sed -e "s#AB_SEED_OFF=5032 AB_SEEDS=16 AB_ROWS_SUFFIX=_g1#AB_SEED_OFF=5016 AB_SEEDS=32 AB_ROWS_SUFFIX=_g1#" \
    -e "s#seeds 5032-5047 only, 4 arms (vio8 = T9e rows, not rerun; 13319 runs 5000-5031; rest1208 15:5x)#seeds 5016-5047, 4 arms (vio8 = T9e rows, not rerun; 13319 runs 5000-5015; rest1208 17:2x rebalance)#" $F > $F.new
bash -n $F.new && mv $F.new $F && chmod +x $F
grep -n -o "AB_SEED_OFF=[0-9]* AB_SEEDS=[0-9]*" $F
nohup setsid bash $F > /dev/null 2>&1 < /dev/null &
sleep 1
tail -1 g1_chain.log
