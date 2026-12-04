#!/bin/bash
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5 OMP_NUM_THREADS=4
cd $R
nice -n 10 $R/.venv/bin/python -u $R/probe/argrev/argrev_replay.py || { echo ARGREV_REPLAY_FAILED; exit 1; }
