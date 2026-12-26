#!/bin/bash
# phases after sel keep the rows and scores that exist. Few CPU threads: with the default the small mask operations of two processes took 20 cores each.
cd "$(dirname "$0")" || exit 1
export AB_PLATFORM=projectb CUDA_DEVICE_ORDER=PCI_BUS_ID HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
mkdir -p onoff
for g in 0 3; do
  n=$(nvidia-smi -i $g --query-compute-apps=pid --format=csv,noheader | grep -c .)
  [ "$n" -gt 0 ] && { echo "GPU $g is in use, nothing started"; exit 1; }
done
[ -s onoff/items.json ] || CUDA_VISIBLE_DEVICES=0 $PY cptn_onoff.py onoff --phase sel >> onoff/sel.log 2>&1 || { echo SEL_FAILED >> onoff/run.log; exit 1; }
CUDA_VISIBLE_DEVICES=0 $PY cptn_onoff.py onoff --shard 0/2 >> onoff/gpu0.log 2>&1 & a=$!
CUDA_VISIBLE_DEVICES=3 $PY cptn_onoff.py onoff --shard 1/2 >> onoff/gpu3.log 2>&1 & b=$!
wait $a; ra=$?; wait $b; rb=$?
echo "exit codes $ra $rb" >> onoff/run.log
$PY cptn_onoff.py --report onoff > onoff/report.txt 2>&1
[ $ra = 0 ] && [ $rb = 0 ] && echo ONOFF_ALL_DONE >> onoff/run.log
