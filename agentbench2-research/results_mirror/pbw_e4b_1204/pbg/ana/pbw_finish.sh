#!/bin/bash
# Window ablation finish (12-04 21:4x): norms on CPU (fp32, 16 threads) now, since the GPUs alternate with the cn2 lanes; when the last
# replay is done (pb/PBW_ALL_DONE), stop pbw_lanes2.sh before its GPU norms (pb/STOP_PBW2; its rreports and summary run first), then PBW_DONE.
W=/home/project-b/LJW/agentbench2/pbg/ana
cd $W
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=pb/logs/pbw.log
say() { echo "$(date '+%F %T') a6000 cpu: $*" >> $LG; }
( until [ -e pb/PBW_ALL_DONE ]; do sleep 2; done; touch pb/STOP_PBW2; say "finish: replays done, pbw_lanes2.sh stops before its GPU norms" ) &
say "finish: CPU norms start (fp32, 16 threads)"
for k in 4B E4B 9B 12B; do
  NORM_CPU=1 CUDA_VISIBLE_DEVICES= NORM_THREADS=16 $HPY -u pbw_norm.py $k >> pb/logs/norm.log 2>&1
  say "norm $k rc $?"
done
wait
until grep -q "summary written" $LG; do sleep 15; done
say "norms: $(grep SUMMARY pb/logs/norm.log | cut -c1-400 | tr '\n' ' ')"
say "PBW_DONE"
