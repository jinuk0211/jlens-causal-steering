#!/bin/bash
# CNQ starter (supervisor program cnq, autostart, so it resumes after a container restart): waits for SETUP_OK and DL_OK, then until
# the CNG lane has finished (its queue empty, no current job, no lane process), then runs lane_q9.sh. Stop: touch /workspace/cnq/STOP
S=/workspace/cnq
LG=$S/logs/lane.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "starter pid $$ (PID1 started $(ps -p 1 -o lstart=))"
last=""
while true; do
  [ -f $S/STOP ] && { say "STOP (starter)"; exit 0; }
  q=$(grep -c . /workspace/cng/queue.txt 2>/dev/null); q=${q:-0}
  cur=0; [ -s /workspace/cng/current.txt ] && cur=1
  lp=$(pgrep -f "/workspace/cng/lane.s[h]" | wc -l)
  st="setup $([ -f $S/SETUP_OK ] && echo ok || echo no), download $([ -f $S/DL_OK ] && echo ok || echo no), CNG queue $q, CNG current $cur, CNG lane $lp"
  [ "$st" != "$last" ] && { say "waiting: $st"; last=$st; }
  [ -f $S/SETUP_OK ] && [ -f $S/DL_OK ] && [ "$q" = 0 ] && [ "$cur" = 0 ] && [ "$lp" = 0 ] && break
  sleep 60
done
say "CNG finished and 9B ready: starting lane_q9.sh"
exec bash $S/lane_q9.sh
