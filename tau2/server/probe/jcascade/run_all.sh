#!/bin/bash
# J-Cascade stage 1 on project-b GPU 0 only (user 11-23: "gpu 0 비어있는데 거기서만 실험"), 3 processes on the A6000, then the analysis.
J=/home/project-b/LJW/tau2-steer/probe/jcascade
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0 JC_GPU_UUID=c27bc2d7 JC_DIR=$J JC_DTYPE=bfloat16 PYTHONDONTWRITEBYTECODE=1
export JC_MODEL=/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
export JC_LENS=$(cat /home/project-b/LJW/tau2-steer/lens_path.txt) PYTHONPATH=$J/data TRITON_CACHE_DIR=/home/project-b/LJW/.cache/triton
PYV=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $J
for s in 0 1 2; do JC_SHARD=$s/3 nice -n 5 $PYV -u stage1_replay.py > logs/stage1a_s$s.log 2>&1 & sleep 20; done
wait
echo "$(date) stage1a done: $(ls out/neurons/*.npz | wc -l) episodes" > logs/stage1b.log
nice -n 5 $PYV -u stage1_analyze.py >> logs/stage1b.log 2>&1
echo "ALL_DONE $?" >> logs/stage1b.log
