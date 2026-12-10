#!/bin/bash
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=4 M1_GPU_UUID=4c593ff4
export JC_MODEL=/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
export TRITON_CACHE_DIR=/home/project-b/LJW/.cache/triton
cd /home/project-b/LJW/tau2-steer/probe/m1
L=logs/rc_chain.log
echo "$(date '+%F %T') waiting for H1 pid 2467056" >> $L
while kill -0 2467056 2>/dev/null; do sleep 30; done
for i in $(seq 1 120); do
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 2)
  [ "$used" -lt 2000 ] && break
  sleep 30
done
echo "$(date '+%F %T') GPU 2 used ${used} MiB; starting m1_rc2" >> $L
[ "$used" -lt 2000 ] || { echo "$(date '+%F %T') GPU 2 still busy; abort" >> $L; exit 1; }
nice -n 5 /home/project-b/LJW/tau2-steer/.venv/bin/python -u m1_rc2.py > logs/rc2.log 2>&1
grep -q RC2_DONE logs/rc2.log || { echo "$(date '+%F %T') rc2 failed" >> $L; exit 1; }
nice -n 10 /home/project-b/LJW/tau2-steer/.venv/bin/python -u m1a_rc.py > logs/m1a_rc.log 2>&1
echo "$(date '+%F %T') m1a_rc rc=$?" >> $L
nice -n 5 /home/project-b/LJW/tau2-steer/.venv/bin/python -u m1b_goodkept.py > logs/goodkept.log 2>&1
grep -q GOODKEPT_DONE logs/goodkept.log && echo "$(date '+%F %T') RC_CHAIN_DONE" >> $L || echo "$(date '+%F %T') goodkept failed" >> $L
