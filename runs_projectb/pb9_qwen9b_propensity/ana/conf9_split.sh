#!/bin/bash
# 12-04 03:5x: the 9B confirmation chain (pbconf_chain.sh 9, started with GPU 2 only) stops after its base step (pbc/STOP is checked
# right after base_fold 1); then it is started again with GPU 1 for set fold 0 and GPU 2 for set fold 1 (base runs and units are kept:
# DONE markers). GPU 1 is free since the E4B confirmation ended at 03:45.
W=/home/project-b/LJW/agentbench2/pb9/ana
cd $W || exit 1
LG=$W/pbc/logs/conf.log
say() { echo "$(date '+%F %T') conf9_split: $*" >> $LG; }
touch pbc/STOP
say "pbc/STOP set: the chain stops after base fold 1, then restarts on GPUs 1 and 2"
while pgrep -f "[p]bconf_chain.sh 9" > /dev/null; do sleep 20; done
[ -e pbc/runs/base_a5000_f1.DONE ] || { say "chain ended without base fold 1 DONE; not restarting"; exit 1; }
rm -f pbc/STOP
say "restart with CONF_G0=1 CONF_G1=2"
CONF_G0=1 CONF_G1=2 exec bash pbconf_chain.sh 9
