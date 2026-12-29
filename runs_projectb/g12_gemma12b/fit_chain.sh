#!/bin/bash
# G12 lens chain on the A5000 pair (GPUs 1+2): after fit d ends, finish the ranges c, b, a from their checkpoints (prompts 0-99
# in all), merge, check against the logit lens; a passing lens becomes lens/g12_own_jlens.pt (the AM dictionary job waits for it).
cd /home/project-b/LJW/agentbench2/g12
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=1,2 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
LG=logs/fit_chain.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
exec 9>logs/.fit_chain.lock
flock -n 9 || { say "lock held"; exit 0; }
say "chain start; waiting for fit d"
while pgrep -f "g12_fit.py fit 75 100 d" > /dev/null; do sleep 30; done
for spec in "75 100 d" "50 75 c" "25 50 b" "0 25 a"; do
  set -- $spec
  [ -f STOP_FIT ] && { say "STOP_FIT"; exit 0; }
  while pgrep -f "g12_fit.py fit $1 $2 $3 " > /dev/null; do say "fit $3 still running elsewhere; waiting"; sleep 60; done
  say "fit $3 (prompts $1-$(($2 - 1))) start"
  $PY -u g12_fit.py fit $1 $2 $3 8 >> logs/fit_${3}_pair.log 2>&1 || { say "fit $3 failed, see logs/fit_${3}_pair.log"; exit 1; }
  say "fit $3 done"
done
$PY -u g12_fit.py merge g12_own_jlens_unchecked a b c d >> $LG 2>&1 || { say "merge failed"; exit 1; }
$PY -u g12_fit.py check g12_own_jlens_unchecked > logs/lens_check_own.log 2>&1
say "check: $(grep -E 'LENS_PASS|LENS_FAIL' logs/lens_check_own.log)"
say "FIT_CHAIN_DONE"
