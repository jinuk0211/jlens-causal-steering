#!/bin/bash
export POS_PROCS=64 OMP_NUM_THREADS=1
P=/workspace/.venv/bin/python
cd /workspace/pos
$P pos_analyze.py dojo 100 && $P pos_analyze.py am 100 && $P pos_report.py dojo am && echo RERUN_DONE
