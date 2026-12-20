#!/bin/bash
# UNI P0b-AM for Q4 (12-19 23:5x KST, dose table needs Q4 AM at bulk 0.16): am_bulk_cap.py on the bf16 rbq4amb base rows (copied from delta),
# Qwen units extra_units_cnq.json (Qwen3.5 4B/9B tokenizer and chat template identical by md5), 48 rows, CPU.
. /workspace/uni/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1 THREADS=16 CUDA_VISIBLE_DEVICES=
nice -n 10 python -u /workspace/uni/am_bulk_cap.py Qwen/Qwen3.5-4B 851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a /workspace/uni/amsrc/home/project-b/LJW/agentbench2/r1203/ana/neq9/steer_am/extra_units_cnq.json /workspace/uni/amsrc/q4/rows_rbq4amb_all.jsonl 48 cpu /workspace/uni/bulk/am_q4.npz > /workspace/uni/logs/p0b_am_q4.log 2>&1 && touch /workspace/uni/P0BAM_q4_OK
