#!/bin/bash
cd /home/project-b/LJW/tau2-steer
for i in $(seq 1 120); do grep -qE "J5_STEP2_DONE|Traceback" probe/logs/j5_step2.log && break; sleep 15; done
grep -q J5_STEP2_DONE probe/logs/j5_step2.log || exit 1
source env.sh; export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5
.venv/bin/python -u probe/j5/j5_veto_diag.py
