#!/bin/bash
# first stage of the leaking story on both cards of a box: engine check (one card), scores (both). usage: am1.sh SHARD
cd /home/project-b/LJW/cptn_1224; S=$1
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
Y=../tau2-steer/.venv/bin/python
CUDA_VISIBLE_DEVICES=0 $Y cptn_am9.py --model=q9 score am_path_q9 $S 2 > qlog/am_score_g0.log 2>&1 &
( [ $S = 0 ] && CUDA_VISIBLE_DEVICES=1 $Y cptn_am9.py --model=q9 check > qlog/am_check.log 2>&1; [ $S = 1 ] && CUDA_VISIBLE_DEVICES=1 $Y cptn_am9.py --model=q9 score am_path_q9 $S 2 > qlog/am_score_g1.log 2>&1 ) &
wait; touch AM1_DONE
