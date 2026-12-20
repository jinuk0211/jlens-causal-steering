#!/bin/bash
# One-shot switcher (2026-12-19 17:xx KST): moves supervisor programs uni_lane<G> from uni_lane2.sh to uni_lane3.sh, each only while
# its lane is idle (last log line "queue empty", i.e. the window-test job is done and the pf1 jobs are no longer in its queues).
# Exits when all four are switched. Respects $S/STOP.
S=/workspace/uni; LG=$S/logs/switch.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "switcher start pid $$"
while true; do
  [ -e $S/STOP ] && { say "STOP"; exit 0; }
  left=0
  for G in 0 1 2 3; do
    C=/etc/supervisor/conf.d/uni_lane$G.conf
    grep -q uni_lane2.sh $C || continue
    left=$((left + 1))
    if tail -n 1 $S/logs/lane_g$G.log | grep -q "queue empty"; then
      sed -i 's|uni_lane2.sh|uni_lane3.sh|' $C
      supervisorctl update uni_lane$G >> $LG 2>&1
      say "g$G switched to uni_lane3.sh"
    fi
  done
  [ $left = 0 ] && { say "all switched"; exit 0; }
  sleep 60
done
