#!/bin/bash
# parallel ranged download of the two Qwen3.5-4B shards (the link is ~10x faster with 8+ connections); sha256 checked
cd /workspace/models/qwen35-4b
B=https://huggingface.co/Qwen/Qwen3.5-4B/resolve/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
CH=100000000
fetch() {  # file url start end out
  local want=$(( $4 - $3 + 1 ))
  for t in $(seq 1 200); do
    [ "$(stat -c %s "$5" 2>/dev/null || echo 0)" = "$want" ] && return 0
    curl -sL -r $3-$4 --max-time 900 --speed-limit 20000 --speed-time 60 -o "$5" "$2"; sleep 2
  done
}
export -f fetch
for f in model.safetensors-00002-of-00002.safetensors model.safetensors-00001-of-00002.safetensors; do
  H=$(curl -sIL --max-time 60 --retry 20 --retry-all-errors "$B/$f")
  size=$(echo "$H" | grep -i "^x-linked-size" | tail -1 | awk "{print \$2}" | tr -d "\r")
  sha=$(echo "$H" | grep -i "^x-linked-etag" | tail -1 | awk "{print \$2}" | tr -d "\r\"")
  if [ -f "$f" ] && [ "$(stat -c %s $f)" = "$size" ] && [ "$(sha256sum $f | cut -c1-64)" = "$sha" ]; then echo "$f already ok"; continue; fi
  rm -f "$f"; mkdir -p "parts_$f"
  n=$(( (size + CH - 1) / CH ))
  seq 0 $((n-1)) | xargs -P 12 -I{} bash -c "s=\$(( {} * $CH )); e=\$(( s + $CH - 1 )); [ \$e -ge $size ] && e=$((size-1)); fetch $f $B/$f \$s \$e parts_$f/\$(printf %05d {})"
  cat $(ls parts_$f/* | sort) > "$f.tmp"
  got=$(stat -c %s "$f.tmp"); h=$(sha256sum "$f.tmp" | cut -c1-64)
  echo "$(date +%T) $f size $got/$size sha $h vs $sha"
  if [ "$got" = "$size" ] && [ "$h" = "$sha" ]; then mv "$f.tmp" "$f"; rm -rf "parts_$f"; else echo "MISMATCH $f"; exit 1; fi
done
echo DL_DONE
