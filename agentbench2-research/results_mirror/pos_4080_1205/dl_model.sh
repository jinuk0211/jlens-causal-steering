#!/bin/bash
# resumable download of Qwen3.5-4B rev 851bf6e (flaky, slow link): retry each file until its size matches
cd /workspace/models/qwen35-4b
B=https://huggingface.co/Qwen/Qwen3.5-4B/resolve/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
for f in config.json chat_template.jinja tokenizer.json tokenizer_config.json vocab.json merges.txt model.safetensors.index.json preprocessor_config.json video_preprocessor_config.json model.safetensors-00002-of-00002.safetensors model.safetensors-00001-of-00002.safetensors; do
  want=$(curl -sIL --max-time 60 --retry 20 --retry-all-errors "$B/$f" | grep -i "^x-linked-size\|^content-length" | tail -1 | awk "{print \$2}" | tr -d "\r")
  for try in $(seq 1 500); do
    have=$(stat -c %s "$f" 2>/dev/null || echo 0)
    [ -n "$want" ] && [ "$have" = "$want" ] && break
    curl -sL -C - --max-time 1800 --speed-limit 1000 --speed-time 120 -o "$f" "$B/$f"
    sleep 3
  done
  echo "$(date +%T) $f have=$(stat -c %s $f) want=$want"
done
echo DL_DONE
