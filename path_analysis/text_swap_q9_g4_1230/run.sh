#!/bin/bash
# run.sh MODEL GPU SHARD N
cd "$(dirname "$0")"; export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$2 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
[ $1 = g4 ] && export HF_HOME=/dev/shm/g4call/hf || export HF_HOME=/workspace/.hf_home
exec ../../tau2-steer/.venv/bin/python -u swap_tool.py --model=$1 $3 $4 > $1_$3.log 2>&1
