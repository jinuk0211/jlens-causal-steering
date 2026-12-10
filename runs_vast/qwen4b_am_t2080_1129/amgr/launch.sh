#!/bin/bash
until grep -q MODEL_DONE /workspace/setup/model.log; do
  pgrep -f "hf download" > /dev/null || { echo "$(date "+%F %T") model download ended without MODEL_DONE" >> /home/project-b/LJW/agentbench2/ana/amgr/chain.log; exit 1; }
  sleep 20
done
exec bash /home/project-b/LJW/agentbench2/ana/run_amgr.sh
