#!/bin/bash
# Table 11 E4B cells (user 12-10), CPU only: t11_select.py (check + s0vg64 + s0nm8g) -> pbx_radd.py -> base_r links from s0nm64g
# (as pbv_setup.sh) -> remove the restored selection arrays (archived in D:\ljw-server-archive\g12-pbg-20261204).
set -e
W=/home/project-b/LJW/agentbench2/pbg/ana
cd $W
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 HF_HUB_OFFLINE=1
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
$HPY -u t11_select.py > pb/logs/t11_select.log 2>&1 || { echo "SELECT FAILED"; tail -5 pb/logs/t11_select.log; exit 1; }
grep -E '^(CHECK|BUILT)' pb/logs/t11_select.log
for e in s0vg64 s0nm8g; do
  grep -q '"radd"' pb/arms_$e.json || $HPY pbx_radd.py pb/arms_$e.json > pb/logs/t11_radd_$e.log 2>&1
  $HPY -c "import json;a=json.load(open('pb/arms_$e.json'));print('$e', a['op'], {k:len(v) for k,v in a['radd'].items()})"
  for fo in 0 1; do
    for ext in jsonl DONE; do
      l=pb/replay/${e}_base_r_s${fo}_a6000.$ext
      [ -e $l ] || [ -L $l ] || ln -s s0nm64g_base_r_s${fo}_a6000.$ext $l
    done
  done
done
ls -la pb/replay | grep -E 's0(vg64|nm8g)_base_r' | awk '{print $9, $10, $11}'
rm -f ne/dict.npz pb/cap_s0/U_s0.npy pb/cap_s0/U_s1.npy
echo "restored arrays removed: $(ls ne pb/cap_s0 | tr '\n' ' ')"
echo T11_SETUP_OK
