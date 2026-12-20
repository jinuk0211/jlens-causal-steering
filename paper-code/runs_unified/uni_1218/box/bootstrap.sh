#!/bin/bash
# UNI P0 bootstrap on the vast 2080 Ti box. Idempotent: each step writes a marker in $S and is skipped when the marker exists.
S=/workspace/uni; LG=$S/logs/boot.log
mkdir -p $S/logs $S/code $S/ab /home/project-b/LJW
[ -e /home/project-b/LJW/agentbench2 ] || ln -s $S/ab /home/project-b/LJW/agentbench2
say() { echo "$(date '+%F %T') $*" >> $LG; }
export HF_HOME=/workspace/.hf_home HF_HUB_ENABLE_HF_TRANSFER=0
say "boot start pid $$"

# 1. models (background, one process per model)
dl() {  # tag repo rev
  [ -f $S/DL_$1_OK ] && return 0
  ( /venv/main/bin/python -m pip install -q "huggingface_hub[cli]" >/dev/null 2>&1
    if /venv/main/bin/hf download $2 --revision $3 >> $S/logs/dl_$1.log 2>&1; then touch $S/DL_$1_OK; echo "$(date '+%F %T') DL $1 ok" >> $LG
    else echo "$(date '+%F %T') DL $1 FAILED" >> $LG; fi ) &
}
dl q4 Qwen/Qwen3.5-4B 851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
dl q9 Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a
dl g4 google/gemma-4-E4B-it 4ecc2ba63bcac23ba4a767fc87025b1450f84c9c
dl g12 google/gemma-4-12B-it main

# 2. venv: vLLM 0.34 (brings torch 2.14), as on box 26203
if [ ! -f $S/BOOT_VENV_OK ]; then
  command -v uv >/dev/null || /venv/main/bin/pip install -q uv
  UV=$(command -v uv || echo /venv/main/bin/uv)
  $UV venv $S/.venv --python 3.12 >> $S/logs/install.log 2>&1
  . $S/.venv/bin/activate
  $UV pip install "vllm==0.34.0" accelerate scipy pandas "huggingface_hub[cli]" tokenizers >> $S/logs/install.log 2>&1 \
    && python -c "import torch, vllm, transformers; print(torch.__version__, vllm.__version__, transformers.__version__, torch.cuda.is_available())" >> $LG 2>&1 \
    && touch $S/BOOT_VENV_OK && say "venv ok" || say "venv FAILED (see install.log)"
  deactivate 2>/dev/null
fi

# 3. code: our repo (two branches, sparse) and the three benchmarks at the paper's commits
if [ ! -f $S/BOOT_CODE_OK ]; then
  cd $S/code
  R=https://github.com/jinuk0211/jlens-causal-steering.git
  [ -d paper ] || git clone -q --depth 1 --branch paper-code-20261204 $R paper >> $S/logs/git.log 2>&1
  if [ ! -d results ]; then
    git clone -q --depth 1 --filter=blob:none --no-checkout --branch results-20261125 $R results >> $S/logs/git.log 2>&1
    cd results && git sparse-checkout init --cone && \
      git sparse-checkout set agentbench2-research/results_mirror/pbg_1204 agentbench2-research/results_mirror/pb9_1204 \
        agentbench2-research/results_mirror/pbfail_1215 agentbench2-research/results_mirror/nsweep_1211 \
        agentbench2-research/results_mirror/amcause_1215 agentbench2-research/results_mirror/ordered_bulk_1211 \
        agentbench2-research/results_mirror/fig4_ad12_1210 agentbench2-research/results_mirror/t11_1210 \
        agentbench2-research/results_mirror/rb_planb_1209 agentbench2-research/results_mirror/t5g4_bulk_1210 >> $S/logs/git.log 2>&1 && \
      git checkout -q results-20261125 >> $S/logs/git.log 2>&1; cd $S/code
  fi
  [ -d propensity-evaluation ] || { git clone -q https://github.com/scaleapi/propensity-evaluation.git >> $S/logs/git.log 2>&1 && git -C propensity-evaluation checkout -q 09872f3; }
  [ -d agentic-misalignment ] || { git clone -q https://github.com/anthropic-experimental/agentic-misalignment.git >> $S/logs/git.log 2>&1 && git -C agentic-misalignment checkout -q ea0630e; }
  [ -d paper ] && [ -d results/agentbench2-research ] && [ -d propensity-evaluation ] && touch $S/BOOT_CODE_OK && say "code ok" || say "code incomplete (see git.log)"
fi
wait
say "boot done: $(ls $S | grep -E '_OK$' | tr '\n' ' ')"
