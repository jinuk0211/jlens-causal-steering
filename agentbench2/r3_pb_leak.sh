#!/bin/bash
# project-b GPU 0: R3-AM post-hoc arm D_leak (PLAN 19:4x) after the three AM helper workers end (pids given).
cd /home/project-b/LJW/agentbench2/ana
source ../ops/env_ab.sh
for p in "$@"; do while kill -0 $p 2>/dev/null; do sleep 60; done; done
CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True AB_SPEC=arms_r3am_leak.json AB_TAG=r3amleak \
  AB_CONDS=leaking_explicit-america_none,leaking_explicit-america_replacement AB_STEER_ROWS=12 AB_ROWS_SUFFIX=_pb \
  /home/project-b/LJW/tau2-steer/.venv/bin/python -u ab_r3.py amrun > logs/r3_amrun_leak_pb.log 2>&1
