#!/bin/bash
# cn2 (12-04): after the Haiku tags of each model are done, select the AM arms (cn2_select.py, parity first) and put them where the
# server lanes look for them (the AM jobs in cn2/ana/q.txt wait on these files). q9 selection on the PC, g4 selection on the server.
# Log ../cn2/after_tag.log; marks ../cn2/q9/ARMS_UP and ../cn2/g4/ARMS_UP.
cd "$(dirname "$0")" || exit 1
W=..
NPY="/c/Users/h/Documents/ChatGPT/vlm interpretability/neuron-explorer/.venv/Scripts/python.exe"
S=/c/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad
AR=D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne9
SRV=/home/project-b/LJW/agentbench2/cn2/ana
LG=$W/cn2/after_tag.log
say() { echo "$(date '+%F %T') $*" | tee -a $LG; }
q9() {
  "$NPY" -I cn2_select.py q9 $W/cn2/q9/tags/tags.jsonl $AR/dict_9b_jbase.npz $AR/amscan_s1.npy $AR/amscan_s1_meta.json \
    $AR/amscan_s1_resnorm.npy $W/results_mirror/l9_1127/arms_l9t.json $W/cn2/tok/q9_tokenizer.json $W/cn2/q9 >> $LG 2>&1 || { say "q9 selection failed"; return 1; }
  bash $S/rcp.sh $W/cn2/q9/arms_cn9.json project-b@<server-ip>:$SRV/ne9/steer_am/arms_cn9.json.part >> $LG 2>&1 || { say "q9 upload failed"; return 1; }
  bash $S/rx.sh "cd $SRV/ne9/steer_am && mv arms_cn9.json.part arms_cn9.json && md5sum arms_cn9.json" >> $LG 2>&1 || { say "q9 rename failed"; return 1; }
  md5sum $W/cn2/q9/arms_cn9.json >> $LG
  touch $W/cn2/q9/ARMS_UP
  say "q9 arms up"
}
g4() {
  bash $S/rcp.sh $W/cn2/g4/tags/tags.jsonl project-b@<server-ip>:$SRV/neg4/tags.jsonl >> $LG 2>&1 || { say "g4 tags upload failed"; return 1; }
  bash $S/rx.sh "cd $SRV && source ../../ops/env_ab.sh && mkdir -p neg4/sel && CUDA_VISIBLE_DEVICES= AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c \
    /home/project-b/LJW/tau2-steer/.venv/bin/python cn2_select.py g4 neg4/tags.jsonl neg4/dict.npz neg4/g4scan.npy neg4/g4scan_meta.json \
    neg4/g4_resnorm_registered.npy src/arms_g4t.json neg4/g4_sets_report.json neg4/sel && mv neg4/sel/arms_cng4.json neg4/steer_am/arms_cng4.json" >> $LG 2>&1 \
    || { say "g4 selection failed"; return 1; }
  touch $W/cn2/g4/ARMS_UP
  say "g4 arms up"
}
say "waiting for tags"
DQ=0; DG=0
while [ $DQ = 0 ] || [ $DG = 0 ]; do
  if [ $DQ = 0 ] && [ -e $W/cn2/q9/TAG_DONE ]; then q9; DQ=1; fi
  if [ $DG = 0 ] && [ -e $W/cn2/g4/TAG_DONE ]; then g4; DG=1; fi
  sleep 30
done
say "AFTER_TAG_DONE"
