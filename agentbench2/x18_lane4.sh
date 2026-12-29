#!/bin/bash
# X18 / X19: a fourth lane on GPU 0 (port 18303) once the banking/travel capture has ended (arms_x18.json exists).
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_dojo/arms_x18.json ] || [ -f X18_STOP ] || grep -q CHAIN_STOPPED logs/x18_chain.log; do sleep 20; done
[ -f ne/steer_dojo/arms_x18.json ] && exec bash x18_lane.sh 0 18303
