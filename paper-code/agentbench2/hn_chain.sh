#!/bin/bash
# OVERNIGHT2 chain: bash hn_chain.sh BENCH GPU NWORKERS. capture -> sets -> 1-unit smoke run (tag smk) -> r1 workers.
B=$1; G=$2; NWK=${3:-1}
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=projectb PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
A=/home/project-b/LJW/agentbench2/ana; V=/home/project-b/LJW/tau2-steer/.venv/bin/python; LG=$A/logs/hn_chain_$B.log
cd $A
echo "$(date '+%F %T') chain $B GPU $G workers $NWK" >> $LG
[ -f hn/$B/CAPTURE_DONE ] || CUDA_VISIBLE_DEVICES=$G $V -u ab_hn.py capture $B > logs/hn_capture_$B.log 2>&1
[ -f hn/$B/CAPTURE_DONE ] || { echo "$(date '+%F %T') capture failed" >> $LG; exit 1; }
[ -f hn/$B/SETS_DONE ] || $V -u ab_hn.py sets $B > logs/hn_sets_$B.log 2>&1
[ -f hn/$B/SETS_DONE ] || { echo "$(date '+%F %T') sets failed" >> $LG; exit 1; }
echo "$(date '+%F %T') sets done" >> $LG
$V -c "import json,ab_hn as H; json.dump({'arms': H.ARMS['r1'][0], 'fold': 0}, open('hn/$B/arms_smk.json','w'))"
U=$($V -c "import json; U=json.load(open('$B/units.json')); print(next(u['uid'] for u in U if u['fold']==0 and u['label']=='target'))")
echo "$U" > hn/$B/smk_uids.txt
[ -f hn/$B/smk_DONE ] || CUDA_VISIBLE_DEVICES=$G AB_ONLY_UIDS=$A/hn/$B/smk_uids.txt AB_BATCH=12 $V -u ab_hn.py run $B smk > logs/hn_smk_$B.log 2>&1
[ -f hn/$B/smk_DONE ] || { echo "$(date '+%F %T') smoke run failed" >> $LG; exit 1; }
echo "$(date '+%F %T') smoke run done, starting r1" >> $LG
[ -f hn/STOP ] && exit 0
for w in $(seq 1 $NWK); do
  CUDA_VISIBLE_DEVICES=$G AB_ROWS_SUFFIX=_g${G}w$w AB_BATCH=${AB_BATCH:-12} setsid $V -u ab_hn.py run $B r1 > logs/hn_r1_${B}_g${G}w$w.log 2>&1 < /dev/null &
  sleep 90
done
wait
echo "$(date '+%F %T') r1 done" >> $LG
