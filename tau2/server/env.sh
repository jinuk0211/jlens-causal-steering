# Source me. Every cache/temp path stays under /home/project-b/LJW (shared account).
L=/home/project-b/LJW
R=$L/tau2-steer
export UV_CACHE_DIR=$L/.cache/uv
export UV_PYTHON_INSTALL_DIR=$L/.cache/uv-python
export HF_HOME=$L/.cache/huggingface
export XDG_CACHE_HOME=$L/.cache
export TMPDIR=$L/.cache/tmp
export PIP_CACHE_DIR=$L/.cache/pip
export TRITON_CACHE_DIR=$L/.cache/triton
export TORCHINDUCTOR_CACHE_DIR=$L/.cache/torchinductor
export MPLCONFIGDIR=$L/.cache/matplotlib
export NLTK_DATA=$L/.cache/nltk_data
export WANDB_DIR=$R/.wandb WANDB_MODE=disabled WANDB_CACHE_DIR=$L/.cache/wandb WANDB_CONFIG_DIR=$L/.cache/wandb
export LITELLM_LOCAL_MODEL_COST_MAP=True
export HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
# CUDA defaults to FASTEST_FIRST: index 5 would be nvidia-smi GPU 2 (A5000) on project-b
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export JLENS_MODEL_LOADER=text_only
export JLENS_UPSTREAM_ROOT=$R/jlens-causal-steering/third_party/upstream
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
export PATH=$L/.local/bin:$PATH
mkdir -p "$TMPDIR" "$TRITON_CACHE_DIR" "$MPLCONFIGDIR" "$WANDB_DIR" "$L/.cache/wandb"
