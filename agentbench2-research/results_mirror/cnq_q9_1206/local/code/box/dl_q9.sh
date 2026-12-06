#!/bin/bash
# CNQ: download Qwen/Qwen3.5-9B @ c202236 to /workspace/models/qwen35-9b (curl with resume, sha256 of the LFS files from the HF API),
# then the HF-cache layout so that from_pretrained(AB_MODEL, revision=AB_REV) resolves offline. CPU and network only; safe to run
# while the CNG lane uses the GPU. Idempotent. Log: /workspace/cnq/logs/dl_q9.log; success: /workspace/cnq/DL_OK
S=/workspace/cnq
. $S/env_q9.sh
D=/workspace/models/qwen35-9b
LG=$S/logs/dl_q9.log
mkdir -p $D $S/logs
say() { echo "$(date '+%F %T') $*" >> $LG; }
[ -f $S/DL_OK ] && { say "DL_OK exists"; exit 0; }
U=https://huggingface.co/$AB_MODEL/resolve/$AB_REV
while read -r f size sha; do
  [ -z "$f" ] && continue
  for t in $(seq 1 40); do
    have=$(stat -c %s $D/$f 2>/dev/null || echo 0)
    [ "$have" = "$size" ] && break
    [ "$have" -gt "$size" ] && rm -f $D/$f
    curl -sSL -C - --connect-timeout 30 --speed-limit 20000 --speed-time 120 -o $D/$f "$U/$f" >> $LG 2>&1
    sleep 5
  done
  have=$(stat -c %s $D/$f 2>/dev/null || echo 0)
  [ "$have" = "$size" ] || { say "DL_FAIL size $f $have != $size"; exit 1; }
  if [ -n "$sha" ]; then
    got=$(sha256sum $D/$f | cut -d' ' -f1)
    [ "$got" = "$sha" ] || { say "SHA_MISMATCH $f"; rm -f $D/$f; exit 1; }
  fi
  say "ok $f $size"
done < $S/q9_files.txt
H=$HF_HOME/hub/models--Qwen--Qwen3.5-9B
mkdir -p $H/snapshots/$AB_REV $H/refs
echo -n $AB_REV > $H/refs/main
for f in $D/*; do ln -sfn $f $H/snapshots/$AB_REV/$(basename $f); done
$PYX - >> $LG 2>&1 <<'PY' || { say "DL_FAIL offline resolution"; exit 1; }
import os
from transformers import AutoConfig, AutoTokenizer
c = AutoConfig.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
t = AutoTokenizer.from_pretrained(os.environ["AB_MODEL"], revision=os.environ["AB_REV"])
tc = getattr(c, "text_config", c)
print("config", c.model_type, "layers", tc.num_hidden_layers, "intermediate", tc.intermediate_size, "vocab", len(t))
assert tc.num_hidden_layers == 32 and tc.intermediate_size == 12288
PY
touch $S/DL_OK
say "DL_OK"
