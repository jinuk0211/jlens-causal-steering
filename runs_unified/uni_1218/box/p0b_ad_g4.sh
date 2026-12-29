#!/bin/bash
# UNI P0b-AD for E4B (12-19 23:2x KST, dose table needs E4B AD at bulk 0.08): ad_bulk_cap.py on the bf16 plan-B base run (copied from delta), CPU.
. /workspace/uni/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 THREADS=16 CUDA_VISIBLE_DEVICES=
nice -n 10 python -u /workspace/uni/ad_bulk_cap.py google/gemma-4-E4B-it 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c /workspace/uni/adsrc_g4/steer_base__rbg4 64 cpu /workspace/uni/bulk/ad_g4.npz > /workspace/uni/logs/p0b_ad_g4.log 2>&1 && touch /workspace/uni/P0BAD_g4_OK
