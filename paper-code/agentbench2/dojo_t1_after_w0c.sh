#!/bin/bash
# dojo TEST worker on GPU 0 once AM worker w0c (python 3953262) finishes s1 and exits (its bash parent was stopped so it does
# not continue to s2/t1; frees GPU 0 memory for this worker).
cd /home/project-b/LJW/agentbench2/ana
echo "$(date '+%F %T') [dojo w0d] waiting for pid 3953262" >> logs/srch_g0.log
while kill -0 3953262 2>/dev/null; do sleep 30; done
bash srch_worker.sh dojo 0d 0 24
