#!/bin/bash
# 12-01 (PB_PLAN.md 12-01 13:2x): wait until GPU 0 has no foreign process (two checks 2 min apart), then start E20 (full episodes,
# port 18304) and, 2 minutes later, E19 (pressure-step replay, port 18303), side by side at 0.45 of GPU memory each. Stop file pb/STOP_G0.
cd /home/project-b/LJW/agentbench2/ana || exit 1
export AB_FORBIDDEN_GPUS=1,2,3,4,5
ok=0
while [ $ok -lt 2 ]; do
  [ -e pb/STOP_G0 ] && exit 0
  if bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh 0 > /dev/null 2>&1; then ok=$((ok + 1)); else ok=0; fi
  sleep 120
done
echo "$(date '+%F %T') wait_g0: GPU 0 free, starting E20 and E19" >> pb/logs/chain_next.log
PB_G0_PORT=18304 PB_G0_W=8 PB_G0_MEM=0.45 setsid -f bash pb_full_g0.sh > /dev/null 2>&1 < /dev/null
sleep 120
PB_G0_PORT=18303 PB_G0_W=8 PB_G0_MEM=0.45 setsid -f bash pb_lane_g0b.sh pdnm64 a6000 pdecr > /dev/null 2>&1 < /dev/null
