#!/bin/bash
# H3-C cross-GPU determinism: 2 processes on GPU 5 (g5a, g5b) and 2 on GPU 2 (g2a, g2b) at the same time, same 3 prompts.
R=/home/project-b/LJW/tau2-steer
declare -A U=([5]=e6c6cfdf [2]=4c593ff4)
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
for g in 5 2; do
  n=$(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | grep -c ${U[$g]})
  [ "$n" = "0" ] || { echo "GPU $g busy ($n)"; exit 1; }
done
pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null && { echo "pilot worker running"; exit 1; }
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] H3-C cross-GPU determinism check started (probe/det_gpu.sh): 3 logged H1 airline hdetect prompts through the live backend.generate (hdetect config), 2 processes on GPU 5 + 2 on GPU 2 concurrently" >> $R/reserve/changes.md
mkdir -p $R/probe/det_gpu $R/probe/logs
cd $R/tau2-bench
for tag in g5a g5b g2a g2b; do
  g=${tag:1:1}
  CUDA_VISIBLE_DEVICES=$g TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/det_gpu.py $tag > $R/probe/logs/det_gpu_$tag.log 2>&1 &
  sleep 3
done
wait
cd $R/tau2-bench && $R/.venv/bin/python $R/probe/det_compare.py > $R/probe/logs/det_compare.log 2>&1
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] H3-C determinism check done: $(tail -1 $R/probe/logs/det_compare.log)" >> $R/reserve/changes.md
echo DET_ALL_DONE
