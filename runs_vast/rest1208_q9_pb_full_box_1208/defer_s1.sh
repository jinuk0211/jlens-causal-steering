#!/bin/bash
# rest1208 16:3x: pre-claim the unclaimed tasks of H_s1 and rH_s1 so the running v2 lanes skip them; list them for lane_q9g_s1.sh.
S=/workspace/pbq
for ph in H_s1 rH_s1; do
  : > $S/q9g/deferred_$ph.txt
  for t in $(cat $S/q9g/list_$ph.txt); do mkdir $S/q9g/claim/$ph/$t 2> /dev/null && echo $t >> $S/q9g/deferred_$ph.txt; done
  echo "$ph deferred $(wc -l < $S/q9g/deferred_$ph.txt), claimed now $(ls $S/q9g/claim/$ph | wc -l)/$(wc -l < $S/q9g/list_$ph.txt)"
done
