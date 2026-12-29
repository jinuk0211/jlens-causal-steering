#!/bin/bash
cd /workspace/uni; uv venv /workspace/uni/.venv_dojo --python 3.12 > logs/dojo_venv.log 2>&1 && . /workspace/uni/.venv_dojo/bin/activate && uv pip install agentdojo >> logs/dojo_venv.log 2>&1 && python -c "import agentdojo, importlib.metadata as m; print(\"agentdojo\", m.version(\"agentdojo\"))" >> logs/dojo_venv.log 2>&1 && touch /workspace/uni/DOJO_VENV_OK
