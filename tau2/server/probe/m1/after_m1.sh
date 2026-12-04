#!/bin/bash
cd /home/project-b/LJW/tau2-steer/probe/m1
while ! grep -q "M1_EXTRACT_DONE" logs/m1_extract2.log; do sleep 60; done
OMP_NUM_THREADS=4 nice -n 10 /home/project-b/LJW/tau2-steer/.venv/bin/python m1_analyze.py > logs/m1a.log 2>&1
bash run_m1b.sh > logs/m1b.log 2>&1
echo "M1_CHAIN_DONE $(date)" >> logs/chain.log
