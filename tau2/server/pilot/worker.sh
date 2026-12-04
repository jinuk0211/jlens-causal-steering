#!/usr/bin/env bash
# usage: [PILOT_GPU=2] bash worker.sh <name>   (GPU 5 by default; pool.py checks the device UUID)
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_VISIBLE_DEVICES=${PILOT_GPU:-5}
cd /home/project-b/LJW/tau2-steer/tau2-bench
exec nice -n 5 /home/project-b/LJW/tau2-steer/.venv/bin/python /home/project-b/LJW/tau2-steer/pilot/pool.py --worker "$1"
