#!/bin/bash
cd /home/project-b/LJW/cptn_1224
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4
PY=../tau2-steer/.venv/bin/python
for g in 0 1; do CUDA_VISIBLE_DEVICES=$g $PY cptn_am9.py --model=q9 score am_path_q9 1 2 > qlog/am_score2_g$g.log 2>&1 & done
wait
ls am_path_q9/score | wc -l
CUDA_VISIBLE_DEVICES= $PY red.py --model=q9 join from2.npz cand_30896.json cand_30814.json > qlog/join.log 2>&1
echo "join rc=$?"
CUDA_VISIBLE_DEVICES= $PY cptn_am9.py --model=q9 choose am_path_q9 > qlog/am_choose.log 2>&1
echo "choose rc=$?"
touch AM2_DONE
