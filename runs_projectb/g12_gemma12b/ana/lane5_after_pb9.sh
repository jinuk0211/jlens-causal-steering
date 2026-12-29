#!/bin/bash
# G12 lane on GPU 5 again once the PB 9B chain (pb9/ana/pb9_chain.sh) has ended with CHAIN9_DONE and GPU 5 has no process.
# If the chain ends without CHAIN9_DONE the lane is not restarted (GPU 5 stays for fixing the 9B run).
cd /home/project-b/LJW/agentbench2/g12/ana || exit 1
LG=logs/g4d_lanes.log
while pgrep -f "[p]b9_chain.sh" > /dev/null; do sleep 60; done
if [ ! -e /home/project-b/LJW/agentbench2/pb9/ana/pb/CHAIN9_DONE ]; then
  echo "$(date '+%F %T') lane GPU 5: PB 9B chain ended without CHAIN9_DONE; lane not restarted" >> $LG
  exit 0
fi
U=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 5)
until [ -z "$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep "$U")" ]; do sleep 20; done
echo "$(date '+%F %T') lane GPU 5 restarted after PB 9B (CHAIN9_DONE)" >> $LG
exec bash g4d_lane.sh 5 18462
