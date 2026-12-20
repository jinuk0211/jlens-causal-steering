#!/bin/bash
# stop the E4B dev chain (wrong Gemma edit) and the confirmation runner; keep base_r replays
cd /home/project-b/LJW/agentbench2/pbg/ana || exit 1
touch pb/STOP pbc/STOP
pkill -f "[p]bconf_chain.sh"
pkill -f "[p]bg_chain.sh"
sleep 1
pkill -f "[p]b_replay.py --api http://127.0.0.1:1847"
for p in $(nvidia-smi --query-compute-apps=pid,gpu_uuid --format=csv,noheader | grep -e "$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 1)" -e "$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i 2)" | cut -d, -f1); do
  c=$(readlink /proc/$p/cwd); case "$c" in /home/project-b/LJW/agentbench2/pbg/*) kill $p;; *) echo "not ours, left: $p $c";; esac
done
sleep 5
mkdir -p pb/replay/bad_preedit_20261204
mv pb/replay/s0nm64g_H1024_* pb/replay/s0nm64g_rH1024_* pb/replay/bad_preedit_20261204/ 2>/dev/null
echo "$(date '+%F %T') stopped by hand: Gemma edit was a pre-norm activation shift (G4AM step 6 says residual add at the block output); H1024 rows moved to pb/replay/bad_preedit_20261204" >> pb/logs/chaing.log
ls pb/replay pb/replay/bad_preedit_20261204
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader -i 1,2
