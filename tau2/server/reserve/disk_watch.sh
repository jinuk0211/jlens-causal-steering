#!/usr/bin/env bash
R=/home/project-b/LJW/tau2-steer; P=$R/pilot; LOG=$R/reserve/disk_watch.log; LIMIT_MB=${LIMIT_MB:-3000}
end=$(( $(date +%s) + 8*3600 )); last=0
while [ $(date +%s) -lt $end ]; do
  free=$(df -B1M /home/project-b | tail -1 | awk '{print $4}')
  now=$(date +%s)
  [ $((now-last)) -ge 300 ] && { echo "$(date '+%m-%d %H:%M:%S') free_mb $free" >> $LOG; last=$now; }
  if [ "$free" -lt "$LIMIT_MB" ] && [ ! -e $P/STOP ]; then
    echo "disk watcher: free ${free} MB < ${LIMIT_MB} MB at $(date '+%m-%d %H:%M:%S')" > $P/STOP
    echo "$(date '+%m-%d %H:%M:%S') STOP created (free_mb $free)" >> $LOG
    echo "- $(date '+%m-%d %H:%M') [h-04 disk watcher] free ${free} MB < ${LIMIT_MB} MB (shared disk filled by another user's job, not LJW); created pilot/STOP so workers finish their current unit and claim no new one; nothing deleted. Remove pilot/STOP and restart workers once space is back." >> $R/reserve/changes.md
    exit 0
  fi
  sleep 60
done
