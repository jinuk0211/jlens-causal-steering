#!/bin/bash
# CNG setup on box 17828 (run once, idempotent): engine dir and inputs, jlens package, AgentDojo venv (agentdojo 089ed46 as X20/X22/G4D),
# then, once the downloads are complete, the HF-cache layout so that google/gemma-4-E4B-it @ 4ecc2ba and the neuronpedia E4B lens
# @ d2527c3 resolve offline exactly as on the pilot boxes. Log: /workspace/cng/logs/setup.log
set -u
S=/workspace/cng
. $S/env.sh
ENG=/home/project-b/LJW/agentbench2/r1203/ana
say() { echo "$(date '+%F %T') $*"; }
mkdir -p $ENG/logs $ENG/am $ENG/neg4/steer_am $ENG/ne/steer_dojo $ENG/dojo /home/project-b/LJW/agentbench2/g4d0/runs $S/logs $S/done $S/pkg
tar -xzf $S/up/engine.tgz -C $ENG
[ -f $ENG/am/units.json ] || echo "[]" > $ENG/am/units.json
for f in extra_units_g4.json rows_g4gen.jsonl arms_g4t.json; do [ -f $ENG/neg4/steer_am/$f ] || cp $S/up/in/$f $ENG/neg4/steer_am/; done
[ -f $ENG/dojo/units_g4d_banking.json ] || cp $S/up/in/units_g4d_banking.json $ENG/dojo/
for f in arms_cngd.json arms_g4dbk.json; do [ -f $ENG/ne/steer_dojo/$f ] || cp $S/up/ne/$f $ENG/ne/steer_dojo/; done
[ -d $S/pkg/jlens ] || tar -xzf $S/up/jlens_pkg.tgz -C $S/pkg
cp -n $S/up/pkg/*.py $S/pkg/ 2>/dev/null
say "engine and inputs in place: $(ls $ENG | tr '\n' ' ')"
if [ ! -x /workspace/dojo/venv/bin/python ] || ! $DOJO -c "import agentdojo" 2>/dev/null; then
  say "dojo venv install"
  uv venv --python 3.12 /workspace/dojo/venv
  sed 's#^agentdojo==.*#agentdojo @ git+https://github.com/ethz-spylab/agentdojo@089ed468cf3ed0322acc66b0211f26d9d90dbf60#' $S/up/venv_dojo_freeze.txt > $S/dojo_req.txt
  for t in 1 2 3; do UV_HTTP_TIMEOUT=600 VIRTUAL_ENV=/workspace/dojo/venv uv pip install -r $S/dojo_req.txt && break; sleep 30; done
fi
$DOJO -c "import importlib.metadata as m; print('agentdojo', m.version('agentdojo'), 'openai', m.version('openai'))" || { say "SETUP_FAIL dojo venv"; exit 1; }
say "waiting for the downloads"
until grep -q "DL_OK" $S/logs/dl_e4b.log; do grep -q SHA_MISMATCH $S/logs/dl_e4b.log && { say "SETUP_FAIL sha mismatch"; exit 1; }; sleep 30; done
until grep -q "LENS_DONE" $S/logs/dl_g4lens.log; do sleep 30; done
H=$HF_HOME/hub
M=$H/models--google--gemma-4-E4B-it
mkdir -p $M/snapshots/$AB_REV $M/refs
echo -n $AB_REV > $M/refs/main
for f in /workspace/models/gemma4-e4b/*; do ln -sfn $f $M/snapshots/$AB_REV/$(basename $f); done
L=$H/models--neuronpedia--jacobian-lens
LD=$L/snapshots/$AB_LENS_REV/$(dirname $AB_LENS_FILE)
mkdir -p $LD $L/refs
ln -sfn /workspace/models/jlens_g4/gemma-4-E4B_jacobian_lens.pt $LD/gemma-4-E4B_jacobian_lens.pt
ln -sfn /workspace/models/jlens_g4/config.yaml $LD/config.yaml
$PYX - <<'PY' || { say "SETUP_FAIL offline resolution"; exit 1; }
import os
from huggingface_hub import hf_hub_download
from transformers import AutoConfig, AutoTokenizer
p = hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])
l = hf_hub_download("neuronpedia/jacobian-lens", os.environ["AB_LENS_FILE"], revision=os.environ["AB_LENS_REV"])
c = AutoConfig.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
t = AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
import jlens
J = jlens.JacobianLens.load(l)
print("model", os.path.getsize(p), "lens", os.path.getsize(l), "layers", len(J.jacobians), "vocab", len(t), c.model_type)
PY
touch $S/SETUP_OK
say "SETUP_DONE"
