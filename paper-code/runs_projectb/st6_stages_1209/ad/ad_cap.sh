#!/bin/bash
# st6 AD capture (banking fold-0 decision units) and arms for one model on GPU G (3 or 5), started when the GPU keeps >= 4 GB free
# after the capture's peak (ad_env.sh reserve; the lock is held only for the start). LIMIT > 0 = smoke capture (tag smk_<M>, no arms). usage: bash ad_cap.sh q4|g4 GPU [LIMIT]
M=$1; G=$2; LIM=${3:-0}
source /home/project-b/LJW/agentbench2/st6/ad/ad_env.sh $M || exit 3
TAG=cap_$M; [ "$LIM" != 0 ] && TAG=smk_$M
LG=$S/logs/cap_$TAG.log
UN=$S/units_q4_x18_banking.json; [ $M = g4 ] && UN=$S/units_g4_vast_banking.json
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "waiting for room on GPU $G: $NCAP MiB free"
reserve $G $NCAP $LG || exit 0
say "capture $M GPU $G free $(free_mb $G) units $UN limit $LIM"
cd $A || exit 1
N0=$(wc -l < $LG)
CUDA_VISIBLE_DEVICES=$G ST6_LIMIT=$LIM $PYX -u st6_ad.py capture $UN $TAG >> $LG 2>&1 < /dev/null 8>&- &
CP=$!
for i in $(seq 1 24); do tail -n +$((N0 + 1)) $LG | grep -q "st6 ad capture 1/" && break; kill -0 $CP 2> /dev/null || break; sleep 5; done
release
wait $CP; RC=$?
say "capture rc=$RC"
[ $RC = 0 ] || exit 5
[ "$LIM" != 0 ] && exit 0
$PYX -u st6_ad.py arms $TAG >> $LG 2>&1 || { say "arms failed"; exit 6; }
touch $S/done/ARMS_$M
say "ARMS_DONE $M"
