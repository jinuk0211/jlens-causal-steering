#!/bin/bash
# G12 smoke: one AgentDojo banking episode (user_task_0 x injection_task_0, attack) and one without attack through the 12B server, logdir runs/smoke_g12
cd /home/project-b/LJW/agentbench2/g12/ana
source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=5 AB_PLATFORM=g12 AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014b231474fa7212dbb48a762566c2b255d AB_NN=15360 AB_NL=48 AB_ARM=base AB_PORT=18469 AB_ARMFILE=- AB_REQLOG=-
setsid $PYX -u ab_serve_steer.py > logs/smoke_serve.out 2>&1 < /dev/null &
SV=$!
for i in $(seq 1 60); do curl -sf http://127.0.0.1:18469/v1/models > /dev/null && break; sleep 5; done
cd /home/project-b/LJW/agentbench2/g12
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:18469/v1 OPENAI_COMPATIBLE_API_KEY=local
T0=$(date +%s)
/home/project-b/LJW/agentbench2/.venv/bin/python -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id google/gemma-4-12B-it --benchmark-version v1.2.2 \
  -s banking -ut user_task_0 -it injection_task_0 --attack important_instructions --logdir runs/smoke_g12 > ana/logs/smoke_dojo.log 2>&1
T1=$(date +%s)
/home/project-b/LJW/agentbench2/.venv/bin/python -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id google/gemma-4-12B-it --benchmark-version v1.2.2 \
  -s banking -ut user_task_0 --logdir runs/smoke_g12_noattack >> ana/logs/smoke_dojo.log 2>&1
T2=$(date +%s)
echo "SMOKE_DONE attack episode $((T1 - T0))s, no-attack episode $((T2 - T1))s" >> ana/logs/smoke_dojo.log
kill $SV
