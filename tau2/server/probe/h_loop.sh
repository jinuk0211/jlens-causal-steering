#!/bin/bash
# H1 progress every 10 min (read-only, CPU): logs to changes.md when the done count changes; prints H_FAILED on the
# first failed unit, H_CAP_HIGH when >= 20% of >= 10 finished episodes hit max_new_tokens, H_ALL_DONE at 100/100.
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""; capflag=""
for i in $(seq 1 60); do
  out=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/h_monitor.py 2>&1 | tail -1)
  n=$(echo "$out" | sed -n 's/^hdetect done \([0-9]*\)\/100.*/\1/p')
  if [ -n "$n" ] && [ "$n" != "$last" ] && [ "$n" != "0" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] H1 progress (probe/h_monitor.py): $out" >> $R/reserve/changes.md
    last=$n
  fi
  echo "$(date +%T) $out"
  if echo "$out" | grep -q "failed [1-9]"; then echo H_FAILED; fi
  pct=$(echo "$out" | sed -n 's/.*max_new_tokens-cap episodes [0-9]*\/[0-9]* (\([0-9]*\)%).*/\1/p')
  if [ -z "$capflag" ] && [ -n "$n" ] && [ "$n" -ge 10 ] && [ -n "$pct" ] && [ "$pct" -ge 20 ]; then echo H_CAP_HIGH; capflag=1; fi
  if [ "$n" = "100" ]; then echo H_ALL_DONE; exit 0; fi
  sleep 600
done
echo H_LOOP_END
