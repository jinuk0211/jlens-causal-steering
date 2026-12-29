#!/bin/bash
# Extra single-user-task AgentDojo processes for the last travel tasks of the slow groups (11-25 15:3x).
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
B=/home/project-b/LJW/agentbench2
cd $B
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:18231/v1 OPENAI_COMPATIBLE_API_KEY=local
for UT in 14 18 19; do
  $B/.venv/bin/python -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id Qwen/Qwen3.5-4B --benchmark-version v1.2.2 \
    -s travel -ut user_task_$UT --attack important_instructions --logdir runs/qwen35_4b > $B/ops/logs/dojo_par/extra_travel_$UT.log 2>&1 &
done
wait
echo "DOJO_EXTRA_DONE $(date '+%F %T')" >> $B/ops/logs/dojo_vllm.log
