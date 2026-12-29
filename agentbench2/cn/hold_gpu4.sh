#!/bin/bash
# holds the shared GPU-4 lock (ana/cn/locks/gpu4.lock, also used by cn2_lane.sh) until the cnpb256c rH1024 set-fold-1 replay server is up,
# so the cn2 lanes do not refill GPU 4 the moment memory frees; then 150 s for allocation, then release. Gives up when the manual job ends.
cd /home/project-b/LJW/agentbench2/ana
exec 9> cn/locks/gpu4.lock
flock 9
echo "$(date "+%F %T") lane g4m:18443 holding gpu4.lock until the cnpb256c rH1024 s1 server is up" >> cn/logs/lanes.log
until grep -q "server up replay cnpb256c_rH1024_s1_a5000" cn/logs/chain.log || [ -e pb/replay/cnpb256c_rH1024_s1_a5000.DONE ] || ! pgrep -f "manual_cnpb25[6]c" > /dev/null; do sleep 15; done
sleep 150
echo "$(date "+%F %T") lane g4m:18443 released gpu4.lock" >> cn/logs/lanes.log
