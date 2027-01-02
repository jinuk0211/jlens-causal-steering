#!/bin/bash
# branch sampling on both cards of the box. usage: fork9.sh ROUND...
cd /home/project-b/LJW/cptn_1224 || exit 1; source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES=0,1 PYTHONUNBUFFERED=1 VLLM_WORKER_MULTIPROC_METHOD=spawn PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
exec $(cat /workspace/g4call/VENV_PATH)/bin/python -u cptn_am9_fork.py run am9_vote "$@"
