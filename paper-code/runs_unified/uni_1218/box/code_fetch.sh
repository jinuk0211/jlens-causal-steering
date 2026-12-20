#!/bin/bash
S=/workspace/uni; LG=$S/logs/boot.log; say() { echo "$(date "+%F %T") $*" >> $LG; }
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
