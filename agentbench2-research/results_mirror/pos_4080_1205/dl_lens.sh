#!/bin/bash
# after the model: the Qwen3.5-4B J-lens used in the paper (neuronpedia/jacobian-lens rev a4114d7, n1000)
until grep -q DL_DONE /workspace/pos/logs/dl_model.log; do sleep 30; done
cd /workspace/models/jlens
B=https://huggingface.co/neuronpedia/jacobian-lens/resolve/a4114d7752d11eb546e6cf372213d7e75526d3a1/qwen3.5-4b/jlens/Salesforce-wikitext
f=Qwen3.5-4B_jacobian_lens_n1000.pt; want=406332644
for try in $(seq 1 500); do
  have=$(stat -c %s "$f" 2>/dev/null || echo 0); [ "$have" = "$want" ] && break
  curl -sL -C - --max-time 1800 --speed-limit 1000 --speed-time 120 -o "$f" "$B/$f"; sleep 3
done
curl -sL --retry 20 --retry-all-errors -o config.yaml "$B/config.yaml"
echo "LENS_DONE $(stat -c %s $f)"
