# CNG (neuron-count scaling on Gemma-4-E4B-it, box 17828): environment for every CNG job. fp16 as the pilot (AB_PLATFORM=t2080).
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0
export PYX=/workspace/.venv/bin/python DOJO=/workspace/dojo/venv/bin/python PYTHONPATH=/workspace/cng/pkg
export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_PLATFORM=t2080
export AB_NE=/home/project-b/LJW/agentbench2/r1203/ana/neg4
export AB_LENS_REV=d2527c3cdbaa60dd4b65cbca1604921f044e989a AB_LENS_FILE=gemma-4-e4b/jlens/Salesforce-wikitext/gemma-4-E4B_jacobian_lens.pt
