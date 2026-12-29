#!/bin/bash
# rest1208 18:2x: hand edited arms to project-b A6000 GPUs 3-5 (user: "gpu 3,4,5 비어있는데 그거 다 활용해서").
# fold 1: every H_s0 task not yet claimed here -> H_s0 and rH_s0 of those tasks go to project-b (claimed here in both phases).
# fold 0: N tasks deferred in both H_s1 and rH_s1 -> H_s1 and rH_s1 go to project-b (removed from the deferred lists, stay claimed here).
S=/workspace/pbq; N=${1:-50}; cd $S/q9g
[ -e s1_release ] && { echo "s1 already released; not moving"; exit 3; }
: > to_pb2_s0.txt
for t in $(cat list_H_s0.txt); do mkdir claim/H_s0/$t 2> /dev/null && echo $t >> to_pb2_s0.txt; done
for t in $(cat to_pb2_s0.txt); do mkdir claim/rH_s0/$t 2> /dev/null || echo "rH_s0 already claimed: $t"; done
comm -12 <(sort deferred_H_s1.txt) <(sort deferred_rH_s1.txt) > /tmp/c2.txt
grep -x -F -f /tmp/c2.txt list_H_s1.txt | tail -n $N > to_pb2_s1.txt
for ph in H_s1 rH_s1; do grep -v -x -F -f to_pb2_s1.txt deferred_$ph.txt > deferred_$ph.txt.new; mv deferred_$ph.txt.new deferred_$ph.txt; done
echo "fold-1 moved $(wc -l < to_pb2_s0.txt) (H_s0 claimed here $(ls claim/H_s0 | wc -l)/161, rH_s0 $(ls claim/rH_s0 | wc -l)/161)"
echo "fold-0 moved $(wc -l < to_pb2_s1.txt); deferred now H_s1 $(wc -l < deferred_H_s1.txt) rH_s1 $(wc -l < deferred_rH_s1.txt) base $(wc -l < deferred_base.txt)"
echo "$(date '+%F %T') moved edited arms to project-b A6000: fold-1 $(wc -l < to_pb2_s0.txt) tasks (H_s0+rH_s0), fold-0 $(wc -l < to_pb2_s1.txt) (H_s1+rH_s1)" >> $S/logs/setup.log
