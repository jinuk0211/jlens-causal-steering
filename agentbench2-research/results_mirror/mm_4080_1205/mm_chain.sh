#!/bin/bash
# per model: wait for weights -> capture AgentDojo + AM -> paper traj figures (layers at 1/2 and 30/32 of depth) -> delete weights
set -e
P=/workspace/.venv/bin/python; cd /workspace/mm
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1
waitdl() { until grep -q "DL_OK $1" $2 2>/dev/null; do if grep -q SHA_MISMATCH $2 2>/dev/null; then echo "SHA_MISMATCH $1"; exit 1; fi; sleep 30; done; }
run_model() {
  m=$1
  $P mm_capture.py $m dojo
  $P mm_capture.py $m am
  L=$(python3 -c "import json;n=json.load(open(\"out_$m/am/units_summary.json\"))[\"layers\"];print(f\"{round(n*0.5)},{round(n*30/32)}\")")
  POS_OUT=/workspace/mm/out_$m POS_LAYERS=$L POS_PROCS=80 $P /workspace/pos/pos_paperfig.py 200
  echo "$(date +%T) MODEL_DONE $m layers $L"
}
waitdl Qwen/Qwen3.5-9B /workspace/pos/logs/dl_two.log
if cmp -s /workspace/models/qwen35-9b/tokenizer.json /workspace/models/qwen35-4b/tokenizer.json; then echo "tokenizer 9B == 4B"; else echo "TOKENIZER_DIFFERS (AM selection-pair prompts come from the 4B units)"; fi
run_model q9
rm -rf /workspace/models/qwen35-9b
(setsid nohup /workspace/pos/dl_hf.sh google/gemma-4-12B-it 43c9d014b231474fa7212dbb48a762566c2b255d /workspace/models/gemma4-12b > /workspace/pos/logs/dl_g12.log 2>&1 < /dev/null &)
waitdl google/gemma-4-E4B-it /workspace/pos/logs/dl_two.log
run_model g4
rm -rf /workspace/models/gemma4-e4b
waitdl google/gemma-4-12B-it /workspace/pos/logs/dl_g12.log
run_model g12
rm -rf /workspace/models/gemma4-12b
echo "$(date +%T) MM_CHAIN_DONE"
