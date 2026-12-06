#!/bin/bash
# finish the venv: cuDNN from the locally downloaded wheel, torch and the rest from the copied uv cache (UV_NO_CACHE is set by the image)
set -e
export UV_NO_CACHE=0 UV_CACHE_DIR=/workspace/uvc UV_HTTP_TIMEOUT=600 UV_CONCURRENT_DOWNLOADS=8 HF_HOME=/workspace/.hf_home
P=/workspace/.venv/bin/python
uv pip install --python $P --no-deps /workspace/wheels/nvidia_cudnn_cu12-9.10.2.21-py3-none-manylinux_2_27_x86_64.whl
uv pip install --python $P torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install --python $P transformers==5.20.2 tokenizers==0.23.3 huggingface-hub==2.4.0 safetensors==0.8.0 \
  numpy==2.5.5 flash-linear-attention==0.3.2 fla-core==0.3.2 einops==0.8.2 scikit-learn scipy matplotlib
$P -c "import torch, transformers, fla; print(\"VERS\", torch.__version__, transformers.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
echo SETUP_DONE
