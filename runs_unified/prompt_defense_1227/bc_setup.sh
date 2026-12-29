#!/bin/bash
# Places the files of basecmp in the UNI tree (new names only) and checks them. usage: bash bc_setup.sh   (from $S/basecmp)
set -e
S=/home/project-b/LJW/uni; Z=$S/basecmp; PY=/home/project-b/LJW/ontoloop/.venv/bin/python; PB=$S/ab/ana
mkdir -p $Z/claim $Z/done $Z/fail $Z/logs $Z/state
for m in q4 q9 g4; do d=$S/ab/r1203/ana/ne$m/steer_am; [ -d $d ] || { echo "missing $d"; exit 1; }; cp -n $Z/arms/arms_bccap_$m.json $PB/pb/; done
cp -n $Z/arms/arms_bccapam_q4.json $S/ab/r1203/ana/neq4/steer_am/
for m in q9 g4; do d=$S/ab/r1203/ana/ne$m/steer_am; cp -n $Z/arms/arms_bcdont_$m.json $Z/arms/extra_units_bcdont_$m.json $Z/arms/rows_bcdont_${m}_old.jsonl $d/; done
$PY $Z/srv/bc_patch.py $PB $PB
diff $PB/pb_serve_v4.py $PB/pb_serve_bc.py || true
diff $PB/pb_run.py $PB/pb_run_bc.py | head -60 || true
grep -c "PB_LMONLY" $PB/pb_serve_bc.py; grep -c "without progress" $PB/pb_common_bc.py
cp $Z/srv/queue_bc.txt $Z/queue_bc.txt
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
CUDA_VISIBLE_DEVICES= HF_HUB_OFFLINE=1 $PY $Z/srv/bc_dont_check.py $Z/arms
echo SETUP_DONE
