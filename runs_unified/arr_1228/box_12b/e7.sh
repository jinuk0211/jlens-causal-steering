#!/bin/bash
# E7 on the rented box: fetch Gemma-4-12B-it, run the 18-answer comparison with delta (g12ref), then E7 itself (g12d). Log: /workspace/arr/logs/e7.log
A=/workspace/arr; P=/home/project-b/LJW; Z=$P/uni/arr1228; D=$P/agentbench2/g12/ana/ne12/steer_am
say() { echo "$(date -u '+%F %T') $*" >> $A/logs/e7.log; }
exec 9> $A/e7.lock; flock -n 9 || { say "already running"; exit 0; }
say "e7 start"
[ -e $A/MODEL_OK_gemma-4-12B-it ] || bash $A/fetch_model.sh google/gemma-4-12B-it 43c9d014b231474fa7212dbb48a762566c2b255d /workspace/.hf_home 9>&-
[ -e $A/MODEL_OK_gemma-4-12B-it ] || { say "FAILED fetch"; exit 1; }
say "model ready, / free $(df -BG --output=avail / | tail -1)"
until [ "$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i 0 | tr -d ' ')" -ge 30000 ]; do sleep 5; done
cp $Z/box_ref/arms_g12ref.json $D/
t=$(date +%s); bash $Z/srv/arr_g12d_box.sh 0 g12ref 9>&-; rc=$?
say "g12ref rc=$rc $(( $(date +%s) - t )) s"
[ $rc = 0 ] || { say "FAILED g12ref"; exit 1; }
$A/.venv/bin/python $Z/srv/box_check.py g12 > $A/logs/check_g12.txt 2>&1; say "check written"
t=$(date +%s); bash $Z/srv/arr_g12d_box.sh 0 g12d 9>&-; rc=$?
say "g12d rc=$rc $(( $(date +%s) - t )) s"
[ $rc = 0 ] && touch $Z/done/E7_g12 && say "E7 DONE" || say "FAILED g12d"
