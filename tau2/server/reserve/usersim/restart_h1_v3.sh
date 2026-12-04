#!/usr/bin/env bash
R=/home/project-b/LJW/tau2-steer; P=$R/pilot; cd $P
for w in w1 w2 w3 w4; do nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null & sleep 25; done
for w in w5 w6; do PILOT_GPU=2 nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null & sleep 25; done
echo "- $(date '+%m-%d %H:%M') [h-04] H1 restart: workers w1-w4 GPU 5, w5-w6 GPU 2 started with proxy v3 (PC pid 13236)" >> $R/reserve/changes.md
wait
