#!/bin/bash
# Gemma-4-E4B J-lens of the paper: neuronpedia/jacobian-lens rev d2527c3c (base-checkpoint lens), with config.yaml
cd /workspace/models/jlens_g4
B=https://huggingface.co/neuronpedia/jacobian-lens/resolve/d2527c3cdbaa60dd4b65cbca1604921f044e989a/gemma-4-e4b/jlens/Salesforce-wikitext
f=gemma-4-E4B_jacobian_lens.pt
want=$(curl -sIL --retry 20 --retry-all-errors "$B/$f" | grep -i "^content-length" | tail -1 | tr -dc 0-9)
echo "want $want"
for try in $(seq 1 500); do
  have=$(stat -c %s "$f" 2>/dev/null || echo 0); [ -n "$want" ] && [ "$have" = "$want" ] && break
  curl -sL -C - --max-time 1800 --speed-limit 1000 --speed-time 120 -o "$f" "$B/$f"; sleep 3
done
curl -sL --retry 20 --retry-all-errors -o config.yaml "$B/config.yaml"
echo "LENS_DONE $(stat -c %s $f)"
