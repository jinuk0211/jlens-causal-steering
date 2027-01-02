#!/bin/bash
# starts the story lanes again after the failed check. usage: relane.sh SHARD NAME
cd /home/project-b/LJW/cptn_1224 || exit 1; mkdir RELANE_$2 2>/dev/null || { echo "already done"; exit 0; }
for p in $(pgrep -f "^bash lane_am.sh"); do kill $p; done; sleep 0.3
for p in $(pgrep -f "cptn_am9.py --model=q9 poolcheck"); do kill $p; done; sleep 4
rm -rf am_path_q9/poolcheck_lock am_path_q9/poolcheck_done
for g in 0 1; do setsid nohup bash lane_am.sh $g $1 2 > /dev/null 2>&1 < /dev/null & done
sleep 1; ps -eo pid,args | grep -E "lane_|cptn_" | grep -v grep
