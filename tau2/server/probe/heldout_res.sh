#!/bin/bash
R=/home/project-b/LJW/tau2-steer
source $R/env.sh; export CUDA_DEVICE_ORDER=PCI_BUS_ID
cd $R/tau2-bench
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] P0 done (124/124); D7 install ON HOLD (smoke: alpha 0.8 regen degenerates into repeated 'Unfortunately, I cannot', see probe/logs/smoke_d7_39.log). Running residuals_u9b for the remaining airline detect episodes now (held-out tasks, pre-reg confirmation (2))." >> $R/reserve/changes.md
nice -n 5 env CUDA_VISIBLE_DEVICES=5 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True $R/.venv/bin/python $R/probe/residuals_u9b.py airline/detect > $R/probe/logs/residuals_u9b_heldout.log 2>&1
rc=$?
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] residuals_u9b for the remaining airline detect episodes (held-out tasks, pre-registered confirmation (2)) exit $rc; $(ls $R/probe/residuals_u9b/airline/detect | wc -l) detect caches in probe/residuals_u9b (log probe/logs/residuals_u9b_heldout.log)" >> $R/reserve/changes.md
echo HELDOUT_DONE
