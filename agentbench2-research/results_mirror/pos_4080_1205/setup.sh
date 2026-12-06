#!/bin/bash
set -e
cd /workspace/pos
export UV_HTTP_TIMEOUT=600 UV_CONCURRENT_DOWNLOADS=4 HF_HOME=/workspace/.hf_home UV_CACHE_DIR=/workspace/.uv_cache
[ -x /workspace/.venv/bin/python ] || uv venv /workspace/.venv --python 3.12
uv pip install --python /workspace/.venv/bin/python torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python /workspace/.venv/bin/python transformers==5.20.2 tokenizers==0.23.3 huggingface-hub==2.4.0 safetensors==0.8.0 \
  numpy==2.5.5 flash-linear-attention==0.3.2 fla-core==0.3.2 einops==0.8.2 scikit-learn scipy matplotlib
/workspace/.venv/bin/python -c "import torch, transformers, fla; print(\"VERS\", torch.__version__, transformers.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
/workspace/.venv/bin/python - <<PY
from huggingface_hub import snapshot_download
p = snapshot_download("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a")
print("MODEL", p)
PY
echo SETUP_DONE
