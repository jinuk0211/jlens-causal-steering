#!/bin/bash
# parallel ranged download of the paper J-lens (neuronpedia/jacobian-lens a4114d7, n1000), sha256 checked
cd /workspace/models/jlens
B=https://huggingface.co/neuronpedia/jacobian-lens/resolve/a4114d7752d11eb546e6cf372213d7e75526d3a1/qwen3.5-4b/jlens/Salesforce-wikitext
f=Qwen3.5-4B_jacobian_lens_n1000.pt; CH=25000000
fetch() { local want=$(( $3 - $2 + 1 )); for t in $(seq 1 200); do [ "$(stat -c %s "$4" 2>/dev/null || echo 0)" = "$want" ] && return 0; curl -sL -r $2-$3 --max-time 600 --speed-limit 20000 --speed-time 60 -o "$4" "$1"; sleep 2; done; }
export -f fetch
H=$(curl -sIL --max-time 60 --retry 20 --retry-all-errors "$B/$f")
size=$(echo "$H" | grep -i "^x-linked-size" | tail -1 | awk "{print \$2}" | tr -d "\r")
sha=$(echo "$H" | grep -i "^x-linked-etag" | tail -1 | awk "{print \$2}" | tr -d "\r\"")
rm -f "$f"; mkdir -p parts; n=$(( (size + CH - 1) / CH ))
seq 0 $((n-1)) | xargs -P 12 -I{} bash -c "s=\$(( {} * $CH )); e=\$(( s + $CH - 1 )); [ \$e -ge $size ] && e=$((size-1)); fetch $B/$f \$s \$e parts/\$(printf %05d {})"
cat $(ls parts/* | sort) > "$f"; h=$(sha256sum "$f" | cut -c1-64)
curl -sL --retry 20 --retry-all-errors -o config.yaml "$B/config.yaml"
if [ "$(stat -c %s $f)" = "$size" ] && [ "$h" = "$sha" ]; then rm -rf parts; echo "LENS_DONE $size $h"; else echo "LENS_MISMATCH $(stat -c %s $f)/$size $h vs $sha"; fi
