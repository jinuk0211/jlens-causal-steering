#!/bin/bash
# h-04 11-19: one top-k builder shard. usage: run_shard.sh <gpu 5|2> <i/n>
source /home/project-b/LJW/tau2-steer/env.sh
G=$1; SH_=$2; U=e6c6cfdf; [ "$G" = "2" ] && U=4c593ff4
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G
SNAP=/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/d2527c3cdbaa60dd4b65cbca1604921f044e989a
M4=/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
cd $R/tau2-bench
nice -n 5 $R/.venv/bin/python -u $R/probe/topk/build_topk.py --model-dir $M4 \
  --lens jlens=$(cat $R/lens_path.txt) jpp=$SNAP/qwen3.5-4b/jpp/Salesforce-wikitext/Qwen3.5-4B_jpp_lens.pt \
  --sim-root data/simulations/pilot --tel-root data/jlens-telemetry/pilot --conds f_detect --domains airline retail telecom \
  --out $R/topk_tmp --trigger $R/jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json \
  --gpu-uuid $U --shard $SH_
echo "SHARD_EXIT $?"
