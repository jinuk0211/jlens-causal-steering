#!/bin/bash
# waits for model, venv and code, patches vLLM for the 2080 Ti (head 512), then starts one lane per GPU. usage: start.sh JOB...
W=/workspace/g4call; cd $W; say() { echo "$(date '+%F %T') start: $*" >> $W/logs/lane.log; }
exec 9> $W/start.lock; flock -n 9 || exit 1
until [ -e VENV_OK ] && [ -e MODEL_OK ] && [ ! -e code.tgz ] && [ -s /home/project-b/LJW/uni/arr1228/srv/arr_serve.py ]; do sleep 3; done
V=$(cat VENV_PATH); F=$(ls $V/lib/python3.12/site-packages/vllm/v1/attention/ops/triton_unified_attention.py)
grep -q _PBF_SM75 $F || { patch $F < vllm_head512.diff >> logs/setup.log 2>&1 && say "patch ok" || { say "PATCH FAILED"; exit 1; }; }
for G in 0 1; do setsid nohup bash lane.sh $G "$@" > /dev/null 2>&1 < /dev/null & done
say "lanes started: $*"
