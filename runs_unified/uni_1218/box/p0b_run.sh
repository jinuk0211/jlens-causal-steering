#!/bin/bash
# UNI P0b launcher: one model per GPU. usage: bash p0b_run.sh TAG GPU
S=/workspace/uni; A=$S/ab/ana; R=$S/code/results/agentbench2-research/results_mirror/pbfail_1215/refs_full
. $S/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PB_A=$A CUDA_VISIBLE_DEVICES=$2
case $1 in
  q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216; ROWS=$R/q4_base_E20.jsonl.gz ;;
  q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288; ROWS=$R/q9_base_rest1208.jsonl.gz ;;
  g4) export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240; ROWS=$R/g4_base.jsonl.gz ;;
esac
mkdir -p $S/bulk; cd $A
python -u $A/bulk_cap.py $ROWS 64 $S/bulk/pb_$1.npz > $S/logs/p0b_$1.log 2>&1 && touch $S/P0B_$1_OK
