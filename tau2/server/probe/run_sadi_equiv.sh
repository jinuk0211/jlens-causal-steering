#!/bin/bash
# SADI chunk-aware fix: tmp_sadi/sadi.py = live official/sadi.py + probe/patch_sadi_chunk.py (live file untouched), then the
# equivalence gate probe/sadi_equiv.py on GPU 2 next to H3 worker w5 (needs >= 13 GB free) -> probe/logs/sadi_equiv.log.
R=/home/project-b/LJW/tau2-steer
S=$R/jlens-causal-steering/src/jlens_causal/official/sadi.py
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
free=$(nvidia-smi --query-gpu=index,memory.free --format=csv,noheader,nounits | awk -F', ' '$1==2{print $2}')
[ "$free" -ge 13000 ] || { log "SADI equivalence test not started: GPU 2 has only $free MiB free"; exit 1; }
mkdir -p $R/tmp_sadi
cp $S $R/tmp_sadi/sadi.py
$R/.venv/bin/python $R/probe/patch_sadi_chunk.py $R/tmp_sadi/sadi.py || { log "SADI patch anchor failed"; exit 1; }
diff -u $S $R/tmp_sadi/sadi.py > $R/probe/logs/sadi_chunkfix.diff
log "SADI equivalence gate started on GPU 2 (probe/sadi_equiv.py; chunk-aware edit in tmp_sadi/sadi.py, live official/sadi.py untouched; diff probe/logs/sadi_chunkfix.diff): patched+chunked vs upstream full-prompt forward on logged trigger prompts"
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/sadi_equiv.py > $R/probe/logs/sadi_equiv.log 2>&1
log "SADI equivalence gate done: $(grep '^SADI_EQUIV' $R/probe/logs/sadi_equiv.log | cut -c1-900)"
echo SADI_EQUIV_RUN_DONE
