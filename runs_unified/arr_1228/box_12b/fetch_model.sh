#!/bin/bash
# Download one model at a fixed revision with the vLLM venv (it has hf-xet). Usage: fetch_model.sh REPO REVISION HF_HOME_DIR
W=/workspace/arr
N=$(basename $1)
L=$W/logs/fetch_$N.log
unset HF_ENDPOINT HF_HUB_OFFLINE
export HF_HOME=$3 HF_HUB_DISABLE_TELEMETRY=1
mkdir -p $3
echo "$(date -u '+%F %T') start $1 $2 -> $3" >> $L
for try in 1 2 3; do
  $W/.venv_vllm/bin/python - $1 $2 >> $L 2>&1 <<'PY'
import sys
from huggingface_hub import snapshot_download
print("model at", snapshot_download(sys.argv[1], revision=sys.argv[2], max_workers=8))
PY
  rc=$?
  [ $rc = 0 ] && { touch $W/MODEL_OK_$N; break; }
  echo "$(date -u '+%F %T') try $try rc=$rc" >> $L; sleep 5
done
echo "$(date -u '+%F %T') end rc=$rc, / free $(df -BM --output=avail / | tail -1), shm free $(df -BM --output=avail /dev/shm | tail -1)" >> $L
