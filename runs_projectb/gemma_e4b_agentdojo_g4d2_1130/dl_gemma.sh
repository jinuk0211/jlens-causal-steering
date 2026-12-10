#!/bin/bash
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export HF_HUB_OFFLINE=0 HF_HUB_ENABLE_HF_TRANSFER=0
/home/project-b/LJW/tau2-steer/.venv/bin/python -c "
from huggingface_hub import snapshot_download
p = snapshot_download('google/gemma-4-E4B-it', revision='4ecc2ba63bcac23ba4a767fc87025b1450f84c9c')
print('DL_DONE', p)
"
