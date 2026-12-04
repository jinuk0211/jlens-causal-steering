#!/bin/bash
# h-04 11-19: wait until every pool worker has exited (pilot/STOP), archive the telecom .failed markers from the
# file-name-too-long bug (one retry), remove STOP, restart w2-w4 (GPU 5) and w5-w6 (GPU 2) with the patched agent.
R=/home/project-b/LJW/tau2-steer; P=$R/pilot
while [ "$(ps -eo args | grep 'pool.py --worker' | grep -vc grep)" != "0" ]; do sleep 20; done
n=0
for f in $P/claims/telecom_*.failed; do
  [ -e "$f" ] || continue
  mv "$f" "$P/claims_failed_archive/$(basename "$f").longname_1119"; n=$((n+1))
done
rm -f $P/STOP
for w in w2 w3 w4; do (cd $P && PILOT_GPU=5 setsid -f bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null); sleep 2; done
for w in w5 w6; do (cd $P && PILOT_GPU=2 setsid -f bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null); sleep 2; done
echo "- $(date '+%m-%d %H:%M') [h-04 restart_after_stop] workers had exited; archived $n telecom .failed markers to claims_failed_archive/*.longname_1119 (retry once with the long-name fix); removed pilot/STOP; restarted w2-w6." >> $R/reserve/changes.md
