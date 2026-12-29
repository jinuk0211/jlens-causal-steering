#!/bin/bash
# st6 PB capture shard on one GPU; the last shard to finish merges the shards and (TAG cap) writes the arms files.
# usage: bash st6_pbcap.sh q4|g4 GPU SHARD NSHARD [TAG] [LIMIT]   (TAG cap = the real capture; other tags are smoke tests)
M=$1; G=$2; I=$3; N=$4; TAG=${5:-cap}; LIM=${6:-0}
source /home/project-b/LJW/agentbench2/st6/st6_env.sh $M a6000 || exit 3
LG=$S/logs/pbcap_${M}_${TAG}_s$I.log
st6_guard $G >> $LG 2>&1 || { echo "$(date '+%F %T') guard refused GPU $G" >> $LG; exit 3; }
NC=20000; [ "$M" = g4 ] && NC=19000
until [ "$(free_mb $G)" -ge $NC ]; do sleep 30; done
cd $W || exit 1
echo "$(date '+%F %T') start $M GPU $G shard $I/$N tag $TAG limit $LIM free $(free_mb $G)" >> $LG
CUDA_VISIBLE_DEVICES=$G ST6_SHARD=$I/$N ST6_TAG=${TAG}_s$I ST6_LIMIT=$LIM $HPY -u st6_pb.py capture >> $LG 2>&1 \
  || { echo "$(date '+%F %T') capture failed" >> $LG; exit 5; }
touch $S/locks/PBCAP_${M}_${TAG}_s$I.DONE
exec 9> $S/locks/pbcap_${M}_$TAG.merge.lock
flock 9
for i in $(seq 0 $((N - 1))); do [ -e $S/locks/PBCAP_${M}_${TAG}_s$i.DONE ] || { echo "$(date '+%F %T') shard $I done, waiting for others" >> $LG; exit 0; }; done
[ -e $S/locks/PBCAP_${M}_${TAG}.MERGED ] && exit 0
$HPY -u st6_pb.py merge $TAG $N >> $LG 2>&1 || { echo "$(date '+%F %T') merge failed" >> $LG; exit 6; }
touch $S/locks/PBCAP_${M}_${TAG}.MERGED
if [ "$TAG" = cap ]; then
  $HPY -u st6_pb.py arms >> $LG 2>&1 || { echo "$(date '+%F %T') arms failed" >> $LG; exit 7; }
  if [ "$M" = g4 ]; then cp $W/pb/arms_st6cm.json $W/pb/arms_st6cy.json $W/pbc/; fi
  touch $S/locks/PBCAP_DONE_$M
fi
echo "$(date '+%F %T') merged, done" >> $LG
