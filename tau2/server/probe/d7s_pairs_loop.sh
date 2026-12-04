#!/bin/bash
# Pairing-invariant check every 10 min on finished D7s pairs (read-only, CPU); logs to changes.md when the
# count of checked pairs changes; stops at the first FAIL (D7S_PAIRS_FAIL) or when all 42 are checked.
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""
for i in $(seq 1 60); do
  out=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/d7s_pairs.py 2>&1 | tail -1)
  rc=${PIPESTATUS[0]}
  n=$(echo "$out" | sed -n 's/^pairs checked \([0-9]*\)\/42.*/\1/p')
  if [ "$n" != "$last" ] && [ -n "$n" ] && [ "$n" != "0" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] D7s pairing invariant (probe/d7s_pairs.py): $out" >> $R/reserve/changes.md
    last=$n
  fi
  echo "$(date +%T) $out"
  if echo "$out" | grep -q "FAIL [1-9]"; then echo D7S_PAIRS_FAIL; exit 1; fi
  if [ "$n" = "42" ]; then echo D7S_PAIRS_ALL_DONE; exit 0; fi
  sleep 600
done
echo D7S_PAIRS_LOOP_END
