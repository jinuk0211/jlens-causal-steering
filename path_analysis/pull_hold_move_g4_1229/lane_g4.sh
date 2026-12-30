#!/bin/bash
# score -> choose -> write -> report on GPU 4; every step goes on where it stopped; waits while somebody else is on the card
cd "$(dirname "$0")"
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=4 HF_HOME=/home/project-b/LJW/.cache/huggingface HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True OMP_NUM_THREADS=4
P=../tau2-steer/.venv/bin/python; D=ad_path_g4; mkdir -p $D
free() { [ -z "$(nvidia-smi -i 4 --query-compute-apps=pid --format=csv,noheader)" ]; }
step() { # name, -, word at the end, command
  for i in 1 2 3; do
    grep -q "$3" $D/$1.log 2>/dev/null && return 0
    while ! free; do echo "$(date '+%F %T') card in use, $1 waits" >> $D/lane.log; sleep 60; done
    echo "$(date '+%F %T') $1 start $i" >> $D/lane.log
    $P cptn_adg4.py --model=g4 $4 >> $D/$1.log 2>&1; rc=$?
    echo "$(date '+%F %T') $1 end rc $rc" >> $D/lane.log
  done
  grep -q "$3" $D/$1.log
}
step score - SCORE_DONE "score $D" && step choose - CHOOSE_DONE "choose $D" && step write - WRITE_DONE "write $D" && step report - REPORT_G4_DONE "report $D" && echo "$(date '+%F %T') ALL_DONE" >> $D/lane.log
