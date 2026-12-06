#!/bin/bash
set -e
export AB_MODEL=/workspace/models/qwen35-4b HF_HUB_OFFLINE=1 AB_CODE=/workspace/code_pc/agentbench2
P=/workspace/.venv/bin/python
cd /workspace/pos
$P pos_capture_mlp.py dojo
$P pos_capture_mlp.py am
echo MLP_CHAIN_DONE
