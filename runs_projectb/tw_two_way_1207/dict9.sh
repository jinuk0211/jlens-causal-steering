#!/bin/bash
# 9B J-lens dictionary for layers 0-7 (the registered dict_9b_jbase covers 8-24, its extension 24-31), CPU only, same lens and code.
B=/home/project-b/LJW/agentbench2
source $B/ops/env_ab.sh
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false AB_THREADS=8 AB_PLATFORM=projectb OMP_NUM_THREADS=8
S=$HF_HOME/hub/models--neuronpedia--jacobian-lens/snapshots
cd $B/ana
nice -n 10 /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_dictcpu.py Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a $S/d2527c3cdbaa60dd4b65cbca1604921f044e989a/qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt $B/tw/out/dict_9b_jbase_L0_7.npz 0 7 > $B/tw/logs/dict9_L0_7.log 2>&1
echo "rc=$?" >> $B/tw/logs/dict9_L0_7.log
