#!/bin/bash
# errguard pairing-invariant check every 10 min (read-only, CPU) vs d7obs; logs to changes.md when the count
# changes; stops at the first FAIL (EG_PAIRS_FAIL) or when all 24 are checked (EG_PAIRS_ALL_DONE).
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""
for i in $(seq 1 60); do
  out=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/d7s_pairs.py --b errguard --tasks 10,15,17,21 --out eg_pairs 2>&1 | tail -1)
  n=$(echo "$out" | sed -n 's/^pairs checked \([0-9]*\)\/24.*/\1/p')
  if [ "$n" != "$last" ] && [ -n "$n" ] && [ "$n" != "0" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] errguard pairing invariant (probe/d7s_pairs.py --b errguard): $out" >> $R/reserve/changes.md
    last=$n
  fi
  echo "$(date +%T) $out"
  if echo "$out" | grep -q "FAIL [1-9]"; then echo EG_PAIRS_FAIL; exit 1; fi
  if [ "$n" = "24" ]; then echo EG_PAIRS_ALL_DONE; exit 0; fi
  sleep 600
done
echo EG_PAIRS_LOOP_END
