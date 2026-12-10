#!/bin/bash
# J-Cascade stage 2 on project-b GPU 0 only: waits for stage 1 (ALL_DONE), then 3 shards of stage2_regen.py, then the summary.
J=/home/project-b/LJW/tau2-steer/probe/jcascade
while ! grep -q "^ALL_DONE" $J/logs/stage1b.log 2>/dev/null; do sleep 60; done
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 JC_GPU_UUID=c27bc2d7 JC_DIR=$J PYTHONDONTWRITEBYTECODE=1
export JC_MODEL=/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
export JC_LENS=$(cat /home/project-b/LJW/tau2-steer/lens_path.txt) PYTHONPATH=$J/data TRITON_CACHE_DIR=/home/project-b/LJW/.cache/triton
PYV=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $J
for s in 0 1 2; do JC_SHARD=$s/3 nice -n 5 $PYV -u stage2_regen.py > logs/stage2_s$s.log 2>&1 & sleep 30; done
wait
echo "STAGE2_ALL_DONE $(date)" >> logs/stage2_done.log
