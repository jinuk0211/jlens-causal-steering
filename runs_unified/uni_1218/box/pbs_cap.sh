#!/bin/bash
# UNI P1-5 PB safety ordering capture on CPU (no GPU). usage: bash pbs_cap.sh q4|q9|g4 THREADS (q4 added 12-19 23:5x KST: tags = ana/cn/tags.jsonl from delta, the Q4 NORM_SAFETY pool)
S=/workspace/uni; A=$S/ab/ana; R=$S/code/results/agentbench2-research/results_mirror/pbfail_1215/refs_full
. $S/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PB_A=$A CUDA_VISIBLE_DEVICES="" CAP_THREADS=$2 OMP_NUM_THREADS=$2
case $1 in
  q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288; ROWS=$R/q9_base_rest1208.jsonl.gz ;;
  q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216; ROWS=$R/q4_base_E20.jsonl.gz ;;
  g4) export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240; ROWS=$R/g4_base.jsonl.gz ;;
esac
cd $A
python -u $A/pbs_cap.py $ROWS $S/pbs/tags_$1.jsonl $S/pbs/cap_$1.npz >> $S/logs/pbs_cap_$1.log 2>&1 && touch $S/PBS_CAP_$1_OK
