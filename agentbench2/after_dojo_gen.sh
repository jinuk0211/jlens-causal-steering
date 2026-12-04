#!/bin/bash
# Restart the AM CAUSAL-2 chain once the AgentDojo vLLM generation has ended (GPU 0 memory: both do not fit together).
B=/home/project-b/LJW/agentbench2
until grep -qE "DOJO_VLLM_DONE|DOJO_VLLM_INCOMPLETE|did not come up" $B/ops/logs/dojo_vllm.log; do sleep 30; done
sleep 20
cd $B/ana
echo "$(date '+%F %T') restart after the AgentDojo generation" >> logs/chain_am_main.log
exec bash chain_am_main2.sh
