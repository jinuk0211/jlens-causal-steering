#!/usr/bin/env bash
# GPU 2: 4B failure-vocab DB over the pilot's finished unsteered episodes, then the 9B episode worker.
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_VISIBLE_DEVICES=2
F=$R/failvocab
SNAP=/home/project-b/LJW/.cache/huggingface/hub/models--neuronpedia--jacobian-lens/snapshots/d2527c3cdbaa60dd4b65cbca1604921f044e989a
M4=/home/project-b/LJW/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
cd $R/tau2-bench
echo "$(date +%T) 4B db pass"
nice -n 5 $R/.venv/bin/python $F/build.py --model-dir $M4 \
  --lens jlens=$(cat $R/lens_path.txt) jpp=$SNAP/qwen3.5-4b/jpp/Salesforce-wikitext/Qwen3.5-4B_jpp_lens.pt \
  --sim-root data/simulations/pilot --tel-root data/jlens-telemetry/pilot --conds detect fitx \
  --out $F/qwen35-4b --trigger $R/jlens-causal-steering/configs/vocab_trigger/airline_qwen35_4b_layer16.json \
  --gpu-uuid 4c593ff4 "$@"
echo "$(date +%T) 4B db exit $?"
mkdir -p $R/pilot9b/logs
cd $F && (nohup bash worker9b.sh g1 >> $R/pilot9b/logs/g1.log 2>&1 < /dev/null &)
echo "$(date +%T) started 9B worker g1"
