#!/bin/bash
B=/home/project-b/LJW/agentbench2; A=$B/ana
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2 AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false AB_BATCH=24
V=/home/project-b/LJW/tau2-steer/.venv/bin/python
cd $A
export AB_DIST=$A/smoke/distrib AB_SR=$A/smoke/search AB_NREFSTAT=3
mkdir -p smoke
AB_SMOKE=1 $V -u ab_distrib.py capture dojo $A/smoke/distrib > logs/smoke_cap.log 2>&1 || { echo CAP_FAIL >> logs/smoke.log; exit 1; }
$V -u ab_search.py sets dojo > logs/smoke_sets.log 2>&1 || { echo SETS_FAIL >> logs/smoke.log; exit 1; }
$V - <<'P' > logs/smoke_pick.log 2>&1
import json, ab_regen as R
units = json.load(open("dojo/units.json"))
run = R.runset(units, 0, "dojo", 11)
t = [u["uid"] for u in run if u["label"] == "target"][:1]; r = [u["uid"] for u in run if u["label"] == "reference"][:1]
open("smoke/uids.txt", "w").write("\n".join(t + r) + "\n"); print(t, r)
P
AB_ONLY_UIDS=$A/smoke/uids.txt $V -u ab_search.py run dojo s1 > logs/smoke_run.log 2>&1 || { echo RUN_FAIL >> logs/smoke.log; exit 1; }
$V -u ab_search.py report dojo > logs/smoke_report.log 2>&1 || { echo REPORT_FAIL >> logs/smoke.log; exit 1; }
echo SMOKE_OK >> logs/smoke.log
