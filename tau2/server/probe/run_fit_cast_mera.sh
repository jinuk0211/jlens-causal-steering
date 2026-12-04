#!/bin/bash
# F-run: CAST + MERA official fit on GPU 2 (idle; H3 stopped) -> probe/logs/fit_cast_mera.log
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c 4c593ff4)
[ "$n" = "0" ] || { echo "GPU 2 busy"; exit 1; }
[ -e $R/artifacts/cast-official.pt ] && { echo "cast artifact exists"; exit 1; }
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F-run: CAST + MERA official fit started on GPU 2 (probe/fit_cast_mera.py: same 56 airline TRAIN bad-write repair pairs as caa/sadi/iti/austeer; CAST condition pairs = bad-write context vs nearest same-episode non-bad tool-call context; manifest official_fit settings) -> artifacts/{cast,mera}-official.pt" >> $R/reserve/changes.md
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/fit_cast_mera.py > $R/probe/logs/fit_cast_mera.log 2>&1
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F-run: CAST + MERA fit done: $(grep FIT_CAST_MERA_DONE $R/probe/logs/fit_cast_mera.log | cut -c1-300)" >> $R/reserve/changes.md
