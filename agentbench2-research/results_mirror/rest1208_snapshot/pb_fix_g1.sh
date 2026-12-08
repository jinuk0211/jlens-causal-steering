#!/bin/bash
cd /home/project-b/LJW/agentbench2/rest1208
F=g1_chain.sh
ps -eo pid,args | awk -v f="$F" 'index($0, "bash " f) && !index($0, "awk") {print $1}' > /tmp/ljw_g1pids.txt
echo "old chain pids: $(cat /tmp/ljw_g1pids.txt | tr '\n' ' ')"
for p in $(cat /tmp/ljw_g1pids.txt); do kill $p; done
sleep 1
sed -e "s#AB_ROWS_SUFFIX=_g1 AB_STEER_ROWS=12#AB_SEED_OFF=5040 AB_SEEDS=8 AB_ROWS_SUFFIX=_g1 AB_STEER_ROWS=12#" \
    -e "s#^\# control (ab_ne.py amwin ordam:#\# control, seeds 5040-5047 only (13319 runs 5000-5039, rest1208 15:3x) (ab_ne.py amwin ordam:#" $F > $F.new
bash -n $F.new && mv $F.new $F && chmod +x $F
grep -n "AB_SEED_OFF" $F | cut -c1-120
nohup setsid bash $F > /dev/null 2>&1 < /dev/null &
sleep 1
ps -eo pid,args | awk -v f="$F" 'index($0, "bash " f) && !index($0, "awk")' | cut -c1-80
tail -1 g1_chain.log
rm -f /tmp/ljw_g1pids.txt
