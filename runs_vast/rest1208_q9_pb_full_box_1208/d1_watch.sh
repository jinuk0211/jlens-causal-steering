#!/bin/bash
# rest1208: when a GPU's 9B lane (lane_q9f.sh) exits, that GPU takes the remaining D1 jobs (lane_d1.sh). GPU 3 runs D1 before its 9B
# chunks (lane_q9f.sh, new copy). Ends when every GPU has passed through lane_d1.sh once after its 9B lane.
S=/workspace/pbq; LG=$S/logs/lane_d1.log
declare -A STARTED
while true; do
  for G in 0 1 2 3; do
    [ -n "${STARTED[$G]}" ] && continue
    if ! pgrep -f "lane_q9f.sh $G\$" > /dev/null && ! pgrep -f "lane_d3.sh $G\$" > /dev/null && grep -q "g$G lane exit" $S/logs/lane_q9f_g$G.log 2> /dev/null; then
      STARTED[$G]=1
      echo "$(date '+%F %T') watch: GPU $G 9B lane exited; D1 jobs" >> $LG
      setsid nohup bash $S/lane_d1.sh $G > /dev/null 2>&1 < /dev/null &
    fi
  done
  [ ${#STARTED[@]} = 4 ] && break
  sleep 60
done
