export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=0
export PB_A=/workspace/pbf/ana PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_ARM=base PB_DTYPE=float16 PB_PORT=18300
