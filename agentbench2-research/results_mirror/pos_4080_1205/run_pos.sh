#!/bin/bash
# position sweep chain (2026-12-05): smoke -> capture dojo, am -> analyze -> report -> lens readout
set -e
export AB_MODEL=/workspace/models/qwen35-4b HF_HUB_OFFLINE=1 AB_CODE=/workspace/code_pc/agentbench2 OMP_NUM_THREADS=1
PY=/workspace/.venv/bin/python
cd /workspace/pos
until grep -q DL_DONE logs/dl_model.log && grep -q "^VERS" logs/setup2.log; do sleep 30; done
echo "$(date +%T) start"
# smoke done 07:59
$PY pos_capture.py dojo
$PY pos_capture.py am
echo "$(date +%T) capture done"
POS_PROCS=64 $PY pos_analyze.py dojo 100
POS_PROCS=64 $PY pos_analyze.py am 100
$PY pos_report.py dojo am
echo "$(date +%T) report done"
until grep -q LENS_DONE logs/dl_lens.log; do sleep 30; done
$PY pos_lens.py dojo am
echo "$(date +%T) CHAIN_DONE"
