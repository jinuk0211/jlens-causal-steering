#!/bin/bash
. /workspace/uni/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false CUDA_VISIBLE_DEVICES= THREADS=32
S=/workspace/uni/amsrc/home/project-b/LJW/agentbench2/r1203/ana
python -u /workspace/uni/am_bulk_cap.py Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a $S/neq9/steer_am/extra_units_cnq.json $S/neq9/steer_am/rows_cnq.jsonl 48 cpu /workspace/uni/bulk/am_q9.npz > /workspace/uni/logs/p0b_am_q9.log 2>&1 && touch /workspace/uni/P0BAM_q9_OK
python -u /workspace/uni/am_bulk_cap.py google/gemma-4-E4B-it 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c $S/neg4/steer_am/extra_units_g4.json $S/neg4/steer_am/rows_cng.jsonl 48 cpu /workspace/uni/bulk/am_g4.npz > /workspace/uni/logs/p0b_am_g4.log 2>&1 && touch /workspace/uni/P0BAM_g4_OK
