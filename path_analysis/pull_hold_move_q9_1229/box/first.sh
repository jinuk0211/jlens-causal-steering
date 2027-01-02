#!/bin/bash
# after the setup: processor self-tests and one trial on each card
cd /home/project-b/LJW/cptn_1224; mkdir -p qlog
until [ -e /workspace/SETUP_OK ]; do sleep 1; done
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
Y=../tau2-steer/.venv/bin/python
CUDA_VISIBLE_DEVICES= $Y cptn_rows.py --model=q9 selftest > qlog/self_rows.log 2>&1 &
CUDA_VISIBLE_DEVICES= $Y cptn_write.py --model=q9 selftest > qlog/self_write.log 2>&1 &
CUDA_VISIBLE_DEVICES=0 $Y trial.py --model=q9 score > qlog/trial_score.log 2>&1 &
CUDA_VISIBLE_DEVICES=1 $Y trial.py --model=q9 write > qlog/trial_write.log 2>&1 &
wait; touch FIRST_DONE
