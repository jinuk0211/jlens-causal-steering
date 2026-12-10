#!/bin/bash
# wait for the given PID (a stopped worker) to exit, then recompute residuals on GPU 5
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_VISIBLE_DEVICES=5
while kill -0 "$1" 2>/dev/null; do sleep 20; done
shift
cd /home/project-b/LJW/tau2-steer/tau2-bench
exec nice -n 5 ../.venv/bin/python ../probe/residuals.py "$@"
