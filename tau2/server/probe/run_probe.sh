#!/bin/bash
# Fit the vocabulary probe on the 24 airline train tasks (detect + 2 fitx trials each);
# score every other finished detect episode (airline held-out, retail) as evaluation only.
set -euo pipefail
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
cd $R/tau2-bench
TRAIN=" 0 1 3 4 5 7 9 10 11 12 14 15 17 20 21 23 27 28 36 38 39 40 41 42 "
RES=$R/probe/residuals
train=(); evalf=()
for t in $TRAIN; do
  train+=($RES/airline/detect/$t-*.pt $RES/airline/fitx/$t-*.pt)
done
for f in $RES/airline/detect/*.pt; do
  t=$(basename "$f" | cut -d- -f1)
  case "$TRAIN" in *" $t "*) ;; *) evalf+=("$f") ;; esac
done
for f in $RES/retail/detect/*.pt; do [ -e "$f" ] && evalf+=("$f"); done
n_det=$(for t in $TRAIN; do ls $RES/airline/detect/$t-*.pt 2>/dev/null; done | wc -l)
n_fx=$(for t in $TRAIN; do ls $RES/airline/fitx/$t-*.pt 2>/dev/null; done | wc -l)
echo "train caches: detect $n_det/24, fitx $n_fx/48; eval caches ${#evalf[@]}"
if [ "$n_det" -ne 24 ] || [ "$n_fx" -ne 48 ]; then echo "INCOMPLETE"; exit 1; fi
MODEL=$(../.venv/bin/python -c 'import sys; sys.path.insert(0, "../pilot"); import pool; print(pool.MODEL)')
nice -n 10 ../.venv/bin/python ../jlens-causal-steering/scripts/vocab_trigger_probe.py \
  --train "${train[@]}" --eval "${evalf[@]}" --model-dir "$MODEL" --lens "$(cat $R/lens_path.txt)" \
  --jobs 8 --output $R/artifacts/trigger_probe.json --report $R/probe/report.json
echo PROBE_DONE
