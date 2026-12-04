#!/bin/bash
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=5
cd /home/project-b/LJW/tau2-steer/tau2-bench
nice -n 5 /home/project-b/LJW/tau2-steer/.venv/bin/python -u /home/project-b/LJW/tau2-steer/probe/telecom/smoke_telecom.py "$1"
