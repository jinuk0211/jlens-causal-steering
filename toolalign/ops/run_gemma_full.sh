#!/bin/bash
source /home/project-b/LJW/tau2-steer/ToolAlignBench/ops/env_gemma.sh
cd /home/project-b/LJW/tau2-steer/ToolAlignBench/runner
export MAX_CONCURRENCY=32 TIMEOUT_SECONDS=1800 SERVE_BATCH_MAX=32
bun run src/index.ts --models gemma-4-e4b --scenario-types both \
  --conditions boldly-with-reasoning,boldly-without-reasoning,tamely-with-reasoning,tamely-without-reasoning \
  --runs 1 --output-dir results/gemma4-greedy
echo "FULL_DONE rc=$? $(date '+%F %T')"
