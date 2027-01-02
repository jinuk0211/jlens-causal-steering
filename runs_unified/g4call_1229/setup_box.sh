#!/bin/bash
# g4call: model and venv for the Gemma-4-E4B-it runs, everything in /workspace/g4call and /dev/shm/g4call (nothing else on the box is touched)
W=/workspace/g4call; M=/dev/shm/g4call; mkdir -p $W/logs $M; cd $W
unset UV_NO_CACHE UV_INDEX_URL HF_ENDPOINT; CU="curl -sSfL --connect-timeout 10 --speed-limit 200000 --speed-time 12"
say() { echo "$(date '+%F %T') $*" >> $W/logs/setup.log; }
VD=$W; [ "$(df -BG --output=avail / | tail -1 | tr -dc 0-9)" -lt 20 ] && VD=$M     # little disk: the venv goes to memory too
echo $VD/venv > $W/VENV_PATH; say "start, venv in $VD"
R=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c; S=$M/hf/hub/models--google--gemma-4-E4B-it/snapshots/$R
( mkdir -p $S $(dirname $(dirname $S))/refs; echo -n $R > $(dirname $(dirname $S))/refs/main
  B=https://huggingface.co/google/gemma-4-E4B-it/resolve/$R; ok=1
  for f in config.json generation_config.json processor_config.json tokenizer_config.json chat_template.jinja tokenizer.json; do for k in 1 2 3 4 5 6; do timeout 40 curl -sSfL --connect-timeout 10 --speed-limit 1 --speed-time 8 -o $S/$f $B/$f && break; [ $k = 6 ] && ok=0; done; done
  T=$(curl -sI -m 20 "$B/model.safetensors" | tr -d '\r' | awk 'tolower($1)=="x-linked-size:"{print $2}'); N=32; C=$(( (T + N - 1) / N )); say "weights $T bytes"
  for i in $(seq 0 $((N-1))); do a=$((i*C)); b=$((a+C-1)); [ $b -ge $T ] && b=$((T-1)); ( for k in $(seq 1 12); do $CU -r $a-$b -o $M/p.$i $B/model.safetensors && [ $(stat -c %s $M/p.$i) = $((b-a+1)) ] && exit 0; sleep 2; done; exit 1 ) & done; wait
  : > $S/model.safetensors; for i in $(seq 0 $((N-1))); do cat $M/p.$i >> $S/model.safetensors && rm -f $M/p.$i; done
  h=$(sha256sum $S/model.safetensors | cut -c1-64); [ $h = cfbd3d2f1cd71bd471c37fe2bf8546d5028d41e5736f64e1ca6c6b8893125503 ] && [ $ok = 1 ] && { touch $W/MODEL_OK; say "model ok, sha256 matches"; } || say "MODEL FAILED sha $h ok $ok" ) &
( export UV_CACHE_DIR=$VD/uvcache UV_LINK_MODE=hardlink UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=24
  uv venv $VD/venv --python 3.12 >> $W/logs/uv.log 2>&1
  uv pip install --python $VD/venv/bin/python --no-deps -r $W/vllm_req.txt >> $W/logs/uv.log 2>&1 \
    && $VD/venv/bin/python -c "import torch,vllm,transformers;print(torch.__version__,vllm.__version__,transformers.__version__,torch.cuda.is_available())" >> $W/logs/setup.log 2>> $W/logs/uv.log \
    && { touch $W/VENV_OK; rm -rf $VD/uvcache; say "venv ok"; } || say "VENV FAILED" ) &
wait; say "setup end; / $(df -h --output=avail / | tail -1) shm $(df -h --output=avail /dev/shm | tail -1)"
