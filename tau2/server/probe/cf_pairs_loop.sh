#!/bin/bash
# cf pairing-invariant check every 10 min (read-only, CPU): cf_obs vs cf_eg, TIME_CUTOFF = FAIL (no max_time);
# logs to changes.md when the count changes; stops at the first FAIL (CF_PAIRS_FAIL) or at 24/24 (CF_PAIRS_ALL_DONE).
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""
for i in $(seq 1 90); do
  out=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/d7s_pairs.py --a cf_obs --b cf_eg --tasks 8,16,32 \
        --seeds 1,2,3,4,5,6,7,8 --no-cutoff --out cf_pairs 2>&1 | tail -1)
  n=$(echo "$out" | sed -n 's/^pairs checked \([0-9]*\)\/24.*/\1/p')
  if [ "$n" != "$last" ] && [ -n "$n" ] && [ "$n" != "0" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] cf pairing invariant (probe/d7s_pairs.py --a cf_obs --b cf_eg --no-cutoff): $out" >> $R/reserve/changes.md
    last=$n
  fi
  echo "$(date +%T) $out"
  if echo "$out" | grep -q "FAIL [1-9]"; then echo CF_PAIRS_FAIL; exit 1; fi
  if [ "$n" = "24" ]; then echo CF_PAIRS_ALL_DONE; exit 0; fi
  sleep 600
done
echo CF_PAIRS_LOOP_END
