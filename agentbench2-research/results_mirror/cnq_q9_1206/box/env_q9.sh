# CNQ (neuron-count scaling on Qwen3.5-9B, box 17828): environment for every CNQ job. fp16 as X22 and L9c (AB_PLATFORM=t2080).
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0
export PYX=/workspace/.venv/bin/python DOJO=/workspace/dojo/venv/bin/python PYTHONPATH=/workspace/cng/pkg
export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_NL=32 AB_PLATFORM=t2080
export AB_NE=/home/project-b/LJW/agentbench2/r1203/ana/neq9
