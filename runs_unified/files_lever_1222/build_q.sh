#!/bin/bash
R=/home/project-b/LJW/uni/p4am; A=/home/project-b/LJW/uni/ab/r1203/ana
cd $R || exit 1
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 CUDA_VISIBLE_DEVICES= UNI_B=0.16
PY=/home/project-b/LJW/ontoloop/.venv/bin/python
for m in q4 q9; do
  if [ "$1" = parity ]; then
    [ -e parity_p2am_$m.json ] || $PY p2am_arms.py $m p2am_sets.json am_$m.npz $A/ne$m/steer_am/arms_uniamb016$m.json parity_p2am_$m.json
    $PY compare_q.py parity_p2am_$m.json $A/ne$m/steer_am/arms_unip2amb016$m.json
  elif [ "$1" = build ]; then
    $PY p4am_arms.py $m p4am_sets_q.json am_$m.npz $A/ne$m/steer_am/arms_uniamb016$m.json $A/ne$m/steer_am/arms_unip4amb016$m.json
    md5sum $A/ne$m/steer_am/arms_unip4amb016$m.json
  fi
done
