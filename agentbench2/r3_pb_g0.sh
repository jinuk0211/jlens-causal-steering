#!/bin/bash
# project-b GPU 0: after the three AM helper workers end (pids given), the R3-TA2 replicate-2 lane.
cd /home/project-b/LJW/agentbench2/ana
for p in "$@"; do while kill -0 $p 2>/dev/null; do sleep 60; done; done
until [ -e r3/ta_sets2.json ]; do sleep 60; done
bash r3_ta2.sh 0 projectb "2" 24 520000
