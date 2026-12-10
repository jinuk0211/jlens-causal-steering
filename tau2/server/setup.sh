#!/usr/bin/env bash
# One-time setup of the tau2 steering pilot under /home/project-b/LJW/tau2-steer.
set -Eeuo pipefail
source /home/project-b/LJW/tau2-steer/env.sh
cd "$R"
BR=agent/official-baselines-tau2
[[ -d jlens-causal-steering/.git ]] || git clone -q --branch $BR --single-branch https://github.com/jinuk0211/jlens-causal-steering.git
[[ -d tau2-bench/.git ]] || git clone -q --branch $BR --single-branch https://github.com/jinuk0211/tau2-bench.git
echo "jlens-causal-steering $(git -C jlens-causal-steering rev-parse HEAD)"
echo "tau2-bench $(git -C tau2-bench rev-parse HEAD)"
bash "$R/fetch_upstreams_oldgit.sh"

BASEPY=$(readlink -f $L/vlm-grounding-steering/.venv/bin/python)
echo "base python $BASEPY"
[[ -x .venv/bin/python ]] || uv venv -q --python "$BASEPY" .venv
uv pip install -q --python .venv/bin/python "torch==2.8.0" --index-url https://download.pytorch.org/whl/cu128
uv pip install -q --python .venv/bin/python "transformers==5.20.2" \
  -e "./jlens-causal-steering[official,dev]" -e "./tau2-bench"
uv pip list --python .venv/bin/python | grep -i -E "^(torch|transformers|jlens|tau2|litellm|scikit-learn|numpy) "

# Jacobian lens (neuronpedia/jacobian-lens@a4114d77) into HF_HOME
.venv/bin/python - <<'PY'
from huggingface_hub import HfApi, hf_hub_download
api = HfApi()
refs = [c.commit_id for c in api.list_repo_commits("neuronpedia/jacobian-lens")]
full = [c for c in refs if c.startswith("a4114d77")]
print("lens commits matching a4114d77:", full[:1], "| latest:", refs[0])
rev = full[0] if full else refs[0]
p = hf_hub_download("neuronpedia/jacobian-lens",
                    "qwen3.5-4b/jlens/Salesforce-wikitext/Qwen3.5-4B_jacobian_lens_n1000.pt", revision=rev)
print("LENS", p)
open("/home/project-b/LJW/tau2-steer/lens_path.txt", "w").write(p + "\n")
PY
.venv/bin/python -I -c "import torch, transformers, tau2, jlens, jlens_causal; from jlens_causal.official import upstream; print('imports ok', torch.cuda.is_available())"
echo SETUP_DONE
