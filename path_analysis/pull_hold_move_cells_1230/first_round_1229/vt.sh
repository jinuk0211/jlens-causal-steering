#!/bin/bash
# idle card of box 30814 (GPU 1): the averages for the real run, then a trial of the scoring on the cells that exist so far (am9_vote_test, not a result). Ends by itself after 8 minutes
cd /home/project-b/LJW/cptn_1224 || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python
[ -e am9_vote/ammean.pt ] || timeout 240 $PY -u cptn_am9_vote.py --model=q9 mean am9_vote > qlog/vote_mean.log 2>&1
cp am9_vote/ammean.pt am9_vote_test/ && timeout 200 $PY -u cptn_am9_vote.py --model=q9 score am9_vote_test 0 1 > qlog/vote_test.log 2>&1
