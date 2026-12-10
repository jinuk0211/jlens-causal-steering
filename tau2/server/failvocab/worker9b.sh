#!/usr/bin/env bash
# One 9B worker; weights streamed from the Hub.  GPU from GPU9B: 5 (A6000, e6c6cfdf, default) or 2 (A5000, 4c593ff4).
# Started only by reserve/gpu5_reserve.py (GPU 5 workers wait for the pilot; the GPU 2 worker runs any time).
if [ "${RESERVED:-}" != 1 ]; then
  echo "$(date '+%m-%d %H:%M:%S') worker9b.sh $1: 9B runs only through reserve/gpu5_reserve.py; not starting"
  exit 0
fi
GPU9B=${GPU9B:-5}
case "$GPU9B" in
  5) UUID=e6c6cfdf ;;
  2) UUID=4c593ff4 ;;
  *) echo "worker9b.sh: unknown GPU9B=$GPU9B"; exit 1 ;;
esac
source /home/project-b/LJW/tau2-steer/env.sh
export CUDA_VISIBLE_DEVICES=$GPU9B JLENS_MODEL_LOADER=stream POOL9B_GPU_UUID=$UUID
cd /home/project-b/LJW/tau2-steer/tau2-bench
exec nice -n 5 /home/project-b/LJW/tau2-steer/.venv/bin/python /home/project-b/LJW/tau2-steer/failvocab/pool9b.py --worker "$1"
