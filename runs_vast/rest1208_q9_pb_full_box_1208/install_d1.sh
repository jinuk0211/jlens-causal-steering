#!/bin/bash
# rest1208 D1 env on 13319: the T9e environment (project-b tau2-steer venv) pinned: torch 2.8.0 cu128, transformers 5.20.2, fla 0.3.2.
B=/workspace/pbq; cd $B
say() { echo "$(date "+%F %T") $*" >> $B/logs/setup.log; }
export UV_NO_CACHE=0 UV_CACHE_DIR=/workspace/uvcache UV_LINK_MODE=copy UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=16
say "install_d1 start"
uv venv .venv_d1 --python 3.12 >> $B/logs/install_d1.log 2>&1
for t in 1 2 3; do
  if VIRTUAL_ENV=$B/.venv_d1 uv pip install -r $B/req_d1.txt --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu128 >> $B/logs/install_d1.log 2>&1; then
    $B/.venv_d1/bin/python -c "import torch, transformers, fla; print(torch.__version__, torch.version.cuda, transformers.__version__, fla.__version__)" >> $B/logs/setup.log 2>&1 && touch $B/INSTALL_D1_OK && say "install_d1 ok (try $t)" && break
  fi
  say "install_d1 try $t failed"
done
