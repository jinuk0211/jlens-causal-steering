#!/bin/bash
# rest1208 16:4x: pre-claim the unclaimed base tasks of fold 0 (the tasks of list_H_s1.txt) so the running lanes finish fold 1 first.
S=/workspace/pbq
: > $S/q9g/deferred_base.txt
for t in $(cat $S/q9g/list_H_s1.txt); do mkdir $S/q9g/claim/base/$t 2> /dev/null && echo $t >> $S/q9g/deferred_base.txt; done
echo "base deferred $(wc -l < $S/q9g/deferred_base.txt), claimed now $(ls $S/q9g/claim/base | wc -l)/$(wc -l < $S/q9g/list_base.txt)"
n=0; for t in $(cat $S/q9g/list_H_s0.txt); do [ -d $S/q9g/claim/base/$t ] || n=$((n + 1)); done; echo "fold-1 base tasks unclaimed: $n"
