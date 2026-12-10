#!/bin/bash
# J5 step 1 (offline, no agent episodes): replay on GPU 5 then features / CV summary.  probe/logs/j5.log
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5
cd $R
$R/.venv/bin/python -u $R/probe/j5/j5_replay.py || { echo J5_REPLAY_FAILED; exit 1; }
$R/.venv/bin/python -u $R/probe/j5/j5_features.py || { echo J5_FEATURES_FAILED; exit 1; }
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] J5 step 1 done: probe/j5/summary.md, summary.json, features.npz" >> $R/reserve/changes.md
echo J5_STEP1_DONE
