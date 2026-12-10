#!/bin/bash
# CAST then MERA root-cause checks on GPU 2 (w5 not started) -> probe/logs/{cast,mera}_rootcause.log
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c 4c593ff4)
[ "$n" = "0" ] || { echo "GPU 2 busy"; exit 1; }
cd $R/tau2-bench
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] CAST + MERA root-cause checks started on GPU 2 (probe/cast_rootcause.py, probe/mera_rootcause.py; h-04 checks (a)-(c) each); f_cast / f_mera stay held" >> $R/reserve/changes.md
CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$PWD/data nice -n 5 $R/.venv/bin/python -u $R/probe/cast_rootcause.py > $R/probe/logs/cast_rootcause.log 2>&1
CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$PWD/data nice -n 5 $R/.venv/bin/python -u $R/probe/mera_rootcause.py > $R/probe/logs/mera_rootcause.log 2>&1
echo ROOTCAUSE_DONE
