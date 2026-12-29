#!/bin/bash
# Builds the arms of the AD request push without the pronoun words (PROTOCOL_adr.md) on delta. No GPU.
set -u
D=/home/project-b/LJW/uni/foc/adr
SD=/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ne/steer_dojo
PYX=/home/project-b/LJW/ontoloop/.venv/bin/python
cd $D || exit 2
cp -n ../adq/adq_arms.py ../adq/ad_g4.npz . || exit 2
md5sum adq_arms.py ad_g4.npz adr_sets_g4.json
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
SNAP=$(ls -d $HF_HOME/hub/models--google--gemma-4-E4B-it/snapshots/4ecc2ba63bcac23ba4a767fc87025b1450f84c9c 2>/dev/null | head -1)
[ -z "$SNAP" ] && SNAP=/home/project-b/.cache/huggingface/hub/models--google--gemma-4-E4B-it/snapshots/4ecc2ba63bcac23ba4a767fc87025b1450f84c9c
echo "snapshot $SNAP"; ls $SNAP | head -20
CUDA_VISIBLE_DEVICES= UNI_B=0.08 $PYX adq_arms.py g4 adr_sets_g4.json ad_g4.npz $SD $SNAP unirnb008 > arms_g4.out 2>&1
echo "rc $?" >> arms_g4.out
cat arms_g4.out
ls -la $SD/arms_unirnb008g4ad_*.json
md5sum $SD/arms_unirnb008g4ad_*.json
$PYX - <<'PY'
import json
from pathlib import Path
SD = Path("/home/project-b/LJW/uni/ab/rb/dojo/ana_c/ne/steer_dojo")
for k in ("ba0", "ba1", "sl0", "sl1"):
    n = json.loads((SD / f"arms_unirnb008g4ad_{k}.json").read_text()); o = json.loads((SD / f"arms_unirqb008g4ad_{k}.json").read_text())
    print(k, "arms", sorted(n["arms"]), "dose %.5f (adq %.5f)" % (n["dose"], o["dose"]), "fold", n["fold"], o["fold"], "hidden", n.get("hidden") == o.get("hidden"),
          "sets", {a: len(v) for a, v in n["sets"].items()}, "dir layers", {a: len(v) for a, v in n["dirs"].items()}, "keys equal", sorted(n) == sorted(o),
          "arm spec", n["arms"]["RQ_mtr"], o["arms"]["RQ_mtr"])
PY
