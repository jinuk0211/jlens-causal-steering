#!/bin/bash
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export HF_HUB_OFFLINE=0 HF_HUB_ENABLE_HF_TRANSFER=0
/home/project-b/LJW/tau2-steer/.venv/bin/python -c "
from huggingface_hub import snapshot_download
p = snapshot_download(\"google/gemma-4-12B-it\", revision=\"43c9d014b231474fa7212dbb48a762566c2b255d\")
print(\"DL_DONE\", p)
"
