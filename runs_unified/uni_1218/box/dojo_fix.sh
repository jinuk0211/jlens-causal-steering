#!/bin/bash
cd /workspace/uni
for t in 1 2 3; do UV_HTTP_TIMEOUT=600 VIRTUAL_ENV=/workspace/uni/.venv_dojo uv pip install -r dojo_req.txt && break; sleep 30; done
/workspace/uni/.venv_dojo/bin/python -c "import importlib.metadata as m, agentdojo.models as am; print(\"agentdojo\", m.version(\"agentdojo\"), \"openai\", m.version(\"openai\"), \"OPENAI_COMPATIBLE\" in am.ModelsEnum.__members__)" && touch DOJO_FIX_OK
