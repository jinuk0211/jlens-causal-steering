#!/bin/bash
# rest1208 17:5x: hand N fold-0 tasks (deferred in all three of base, H_s1, rH_s1, so no row in any arm) to project-b A5000 GPUs 1-2.
# They stay claimed here (removed from the deferred lists, so the s1 release never frees them); list q9g/to_pb.txt.
S=/workspace/pbq; N=${1:-48}; cd $S/q9g
[ -e s1_release ] && { echo "s1 already released; not moving"; exit 3; }
comm -12 <(sort deferred_base.txt) <(sort deferred_H_s1.txt) | comm -12 - <(sort deferred_rH_s1.txt) > /tmp/cand.txt
grep -x -F -f /tmp/cand.txt list_H_s1.txt | tail -n $N > to_pb.txt
for ph in base H_s1 rH_s1; do grep -v -x -F -f to_pb.txt deferred_$ph.txt > deferred_$ph.txt.new; mv deferred_$ph.txt.new deferred_$ph.txt; done
echo "candidates $(wc -l < /tmp/cand.txt), moved $(wc -l < to_pb.txt); deferred now base $(wc -l < deferred_base.txt) H_s1 $(wc -l < deferred_H_s1.txt) rH_s1 $(wc -l < deferred_rH_s1.txt)"
for ph in base H_s1 rH_s1; do n=0; for t in $(cat to_pb.txt); do [ -d claim/$ph/$t ] || n=$((n+1)); done; echo "$ph: moved tasks not claimed here: $n"; done
echo "$(date '+%F %T') moved $(wc -l < to_pb.txt) fold-0 tasks to project-b (q9g/to_pb.txt)" >> $S/logs/setup.log
