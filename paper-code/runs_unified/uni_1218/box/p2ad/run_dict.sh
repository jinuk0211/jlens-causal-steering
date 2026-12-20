#!/bin/bash
# UNI P2 readout dictionary on CPU. usage: bash run_dict.sh q9|g4 THREADS
S=/workspace/uni; . $S/.venv/bin/activate
export HF_HOME=/workspace/.hf_home CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=$2
python -u $S/p2ad/in_dict.py $1 $S/p2ad/dict_$1.npz $2 >> $S/logs/p2ad_dict_$1.log 2>&1 && touch $S/P2AD_DICT_$1_OK
