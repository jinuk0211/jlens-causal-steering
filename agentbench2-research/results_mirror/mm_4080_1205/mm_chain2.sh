#!/bin/bash
# restart of mm_chain.sh after the 9B OOM (the GPU is shared with the pos_swap jobs of another session):
# each model runs only after no process has held GPU memory for 90 s; 9B weights live in /dev/shm; the 12B download
# starts as soon as the E4B download is complete (disk); figures -> out_<m>/paperfig
set -e
P=/workspace/.venv/bin/python; cd /workspace/mm
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
waitdl() { until grep -q "DL_OK $1" $2 2>/dev/null; do if grep -q SHA_MISMATCH $2 2>/dev/null; then echo "SHA_MISMATCH $1"; exit 1; fi; sleep 30; done; }
waitgpu() { local ok=0; while [ $ok -lt 3 ]; do if [ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ]; then ok=$((ok+1)); else ok=0; fi; sleep 30; done; echo "$(date +%T) GPU_FREE $1"; }
run_model() {
  m=$1
  waitgpu $m
  $P mm_capture.py $m dojo
  $P mm_capture.py $m am
  L=$(python3 -c "import json;n=json.load(open(\"out_$m/am/units_summary.json\"))[\"layers\"];print(f\"{round(n*0.5)},{round(n*30/32)}\")")
  POS_OUT=/workspace/mm/out_$m POS_LAYERS=$L POS_PROCS=80 $P /workspace/pos/pos_paperfig.py 200
  echo "$(date +%T) MODEL_DONE $m layers $L"
}
( waitdl google/gemma-4-E4B-it /workspace/pos/logs/dl_two.log
  echo "$(date +%T) START_DL_12B"
  setsid nohup /workspace/pos/dl_hf.sh google/gemma-4-12B-it 43c9d014b231474fa7212dbb48a762566c2b255d /workspace/models/gemma4-12b > /workspace/pos/logs/dl_g12.log 2>&1 < /dev/null ) &
echo "$(date +%T) CHAIN2_START"
run_model q9
rm -f /workspace/models/qwen35-9b; rm -rf /dev/shm/qwen35-9b
waitdl google/gemma-4-E4B-it /workspace/pos/logs/dl_two.log
run_model g4
rm -rf /workspace/models/gemma4-e4b
waitdl google/gemma-4-12B-it /workspace/pos/logs/dl_g12.log
run_model g12
rm -rf /workspace/models/gemma4-12b
echo "$(date +%T) MM_CHAIN_DONE"
