#!/bin/bash
# shard 1 of Qwen3.5-4B in 16 parallel pieces, checked against the sha256 that is the blob's name on the hub
cd /dev/shm/q4 || exit 1
U=https://huggingface.co/Qwen/Qwen3.5-4B/resolve/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/model.safetensors-00001-of-00002.safetensors
H=$(curl -sI $U | tr -d '\r'); SHA=$(echo "$H" | awk 'tolower($1)=="x-linked-etag:"{gsub(/"/,"",$2);print $2}'); N=$(echo "$H" | awk 'tolower($1)=="x-linked-size:"{print $2}')
echo "size $N sha $SHA"; [ -n "$SHA" ] && [ -n "$N" ] || exit 1
mkdir -p pc; K=16; S=$(( (N + K - 1) / K ))
for i in $(seq 0 $((K-1))); do a=$((i*S)); b=$((a+S-1)); [ $b -ge $N ] && b=$((N-1)); W=$((b-a+1))
  ( for t in 1 2 3 4 5 6 7 8; do h=$(stat -c %s pc/$i 2>/dev/null || echo 0); [ $h -ge $W ] && break
      curl -sL --speed-limit 200000 --speed-time 15 -r $((a+h))-$b $U >> pc/$i; done ) & done; wait
B=hf/hub/models--Qwen--Qwen3.5-4B/blobs; for i in $(seq 0 $((K-1))); do cat pc/$i; rm pc/$i; done > $B/$SHA.part
[ "$(sha256sum < $B/$SHA.part | cut -d' ' -f1)" = "$SHA" ] || { echo BAD_SHA; exit 1; }
mv $B/$SHA.part $B/$SHA; ln -sf ../../blobs/$SHA hf/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/model.safetensors-00001-of-00002.safetensors
rm -f $B/*.incomplete; echo DL_OK
