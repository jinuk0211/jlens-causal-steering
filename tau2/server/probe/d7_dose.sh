#!/bin/bash
R=/home/project-b/LJW/tau2-steer
source $R/env.sh; export CUDA_DEVICE_ORDER=PCI_BUS_ID
cd $R/tau2-bench
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] D7 dose check started on GPU 5 (train write prompts only, alpha 0-0.8, steered 2nd pass; probe/d7_dose.py, log probe/logs/d7_dose.log)" >> $R/reserve/changes.md
nice -n 5 env CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data PYTHONPATH=$R/tmp_d7/src PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  $R/.venv/bin/python $R/probe/d7_dose.py > $R/probe/logs/d7_dose.log 2>&1
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] D7 dose check exit $? (probe/d7_dose.json)" >> $R/reserve/changes.md
echo DOSE_SH_DONE
