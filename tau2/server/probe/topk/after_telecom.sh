#!/bin/bash
# h-04 11-19: once the telecom pool workers have exited (queue finished), build telecom top-k on GPU 2 (GPU 5 keeps airline/retail).
R=/home/project-b/LJW/tau2-steer
while [ "$(ps -eo args | grep 'pool.py --worker' | grep -vc grep)" != "0" ]; do sleep 30; done
echo "- $(date '+%m-%d %H:%M') [h-04 after_telecom] pool workers exited (telecom f_detect done); starting telecom all-layer top-k on GPU 2 (probe/topk/run_topk_gpu2.sh telecom -> topk_tmp, moved to the PC by the puller)." >> $R/reserve/changes.md
bash $R/probe/topk/run_topk_gpu2.sh telecom > $R/probe/topk/run_telecom.log 2>&1
