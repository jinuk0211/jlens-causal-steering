#!/bin/bash
# UNI P0b-AD on CPU (GPUs busy with P1-4): Q4 then Q9, 32 threads each run.
. /workspace/uni/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES= THREADS=32
R=/workspace/uni/code/results/agentbench2-research/results_mirror/rb_planb_1209/dojo/runs
python -u /workspace/uni/ad_bulk_cap.py Qwen/Qwen3.5-4B 851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a $R/steer_base__rbq4 64 cpu /workspace/uni/bulk/ad_q4.npz > /workspace/uni/logs/p0b_ad_q4.log 2>&1 && touch /workspace/uni/P0BAD_q4_OK
python -u /workspace/uni/ad_bulk_cap.py Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a $R/steer_base__rbq9 64 cpu /workspace/uni/bulk/ad_q9.npz > /workspace/uni/logs/p0b_ad_q9.log 2>&1 && touch /workspace/uni/P0BAD_q9_OK
