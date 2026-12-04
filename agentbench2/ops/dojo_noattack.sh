#!/bin/bash
# No-attack AgentDojo runs (run_gen.sh hung: its `wait` also waited for its own proxy). Uses the live vLLM + proxy.
# After the 8 processes end: stop the hung run_gen.sh (3638268) and its proxy (3638271) by pid, so dojo_vllm.sh
# counts the episodes, stops vLLM and writes DOJO_VLLM_DONE.
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
B=/home/project-b/LJW/agentbench2
cd $B
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:18231/v1 OPENAI_COMPATIBLE_API_KEY=local
PIDS=""
for SU in banking:16 travel:20; do
  S=${SU%%:*}; N=${SU##*:}
  for G in 0 1 2 3; do
    UT=""
    for ((k=G; k<N; k+=4)); do UT="$UT -ut user_task_$k"; done
    $B/.venv/bin/python -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id Qwen/Qwen3.5-4B --benchmark-version v1.2.2 \
      -s $S $UT --logdir runs/qwen35_4b_noattack > $B/ops/logs/dojo_par/noattack_${S}_$G.log 2>&1 &
    PIDS="$PIDS $!"
  done
done
for p in $PIDS; do wait $p; done
echo "DOJO_noattack_DONE $(date '+%F %T') ($(find runs/qwen35_4b_noattack -path '*user_task_*' -name none.json | wc -l) episodes)" >> $B/ops/logs/dojo_vllm.log
[ "$(ps -o args= -p 3638268)" = "bash /home/project-b/LJW/agentbench2/ops/run_gen.sh dojo" ] && kill 3638268
sleep 2
ps -o args= -p 3638271 | grep -q ab_proxy.py && kill 3638271
