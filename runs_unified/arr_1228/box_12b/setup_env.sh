#!/bin/bash
# arr1228 on the rented RTX 5090 box: two venvs, installed side by side.
#   .venv_vllm : the 202 pins of delta ontoloop/.venv (vLLM 0.34.0, torch 2.14.0), for PropensityBench (E3)
#   .venv      : torch 2.8.0 cu128 + transformers 5.20.2, the engine of the saved Gemma-4-12B-it runs (E7)
# The uv cache sits on /dev/shm because / has only 52 GB. Usage: setup_env.sh vllm|hf
W=/workspace/arr
KIND=$1
L=$W/logs/setup_$KIND.log
cd $W || exit 1
avail() { df -BM --output=avail $1 | tail -1 | tr -dc '0-9'; }
say() { echo "$(date -u '+%F %T') $*" >> $L; }
unset UV_NO_CACHE UV_INDEX_URL HF_ENDPOINT
export UV_CACHE_DIR=/dev/shm/uvcache_$KIND UV_LINK_MODE=copy UV_HTTP_TIMEOUT=300
say "start $KIND, / free $(avail /) MB, shm free $(avail /dev/shm) MB"

guarded() {
  "$@" >> $L 2>&1 &
  local P=$!
  while kill -0 $P 2> /dev/null; do
    if [ "$(avail /)" -lt 3000 ] || [ "$(avail /dev/shm)" -lt 1000 ]; then
      say "GUARD: disk or shm nearly full, stop uv"
      kill $P; break
    fi
    sleep 1
  done
  wait $P
}

if [ "$KIND" = vllm ]; then
  V=$W/.venv_vllm
  [ -x $V/bin/python ] || uv venv $V --python 3.12 >> $L 2>&1
  guarded uv pip install --python $V/bin/python --no-deps -r $W/vllm_req.txt || { say "FAILED install"; exit 1; }
  $V/bin/python - >> $L 2>&1 <<'EOF' || { say "FAILED check"; exit 1; }
import sys
from importlib import metadata
want = dict(l.strip().split("==") for l in open("/workspace/arr/vllm_req.txt") if "==" in l)
norm = lambda s: s.lower().replace("_", "-").replace(".", "-")
have = {norm(d.metadata["Name"]): d.version for d in metadata.distributions() if d.metadata["Name"]}
bad = [(k, v, have.get(norm(k))) for k, v in want.items() if have.get(norm(k)) != v]
import torch, transformers, vllm
print("pins", len(want), "mismatch", bad)
print("torch", torch.__version__, "cuda", torch.version.cuda, "transformers", transformers.__version__, "vllm", vllm.__version__)
x = torch.randn(2048, 2048, device="cuda", dtype=torch.float16)
print("gpu", torch.cuda.get_device_name(0), "matmul finite", bool(torch.isfinite((x @ x).float()).any()))
sys.exit(1 if bad else 0)
EOF
else
  V=$W/.venv
  [ -x $V/bin/python ] || uv venv $V --python 3.12 >> $L 2>&1
  guarded uv pip install --python $V/bin/python "torch==2.8.0" --index-url https://download.pytorch.org/whl/cu128 || { say "FAILED torch"; exit 1; }
  guarded uv pip install --python $V/bin/python "transformers==5.20.2" "numpy==2.5.5" "tokenizers==0.23.3" "safetensors==0.8.0" huggingface_hub accelerate || { say "FAILED packages"; exit 1; }
  $V/bin/python - >> $L 2>&1 <<'EOF' || { say "FAILED check"; exit 1; }
import torch, transformers, tokenizers, numpy
print("torch", torch.__version__, "transformers", transformers.__version__, "tokenizers", tokenizers.__version__, "numpy", numpy.__version__)
x = torch.randn(2048, 2048, device="cuda", dtype=torch.float16)
print("gpu", torch.cuda.get_device_name(0), "matmul finite", bool(torch.isfinite((x @ x).float()).any()))
EOF
fi
rm -rf /dev/shm/uvcache_$KIND
touch $W/ENV_OK_$KIND
say "OK $KIND, / free $(avail /) MB, shm free $(avail /dev/shm) MB"
