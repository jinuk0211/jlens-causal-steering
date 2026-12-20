#!/bin/bash
# After the held-out (fold 1) reverse worker exits, a second CPU worker takes the selection fold from the end; the first worker reaches it from the front.
cd /home/project-b/LJW/agentbench2/ana
while kill -0 2534467 2>/dev/null; do sleep 20; done
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=12 MKL_NUM_THREADS=12 OPENBLAS_NUM_THREADS=12 HF_HOME=/home/project-b/LJW/.cache/huggingface HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
/home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_flowfig_w2.py tacap 12 0 rev > fig_flow/tacap_w3.log 2>&1
