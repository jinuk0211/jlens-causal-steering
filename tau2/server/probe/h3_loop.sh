#!/bin/bash
# H3-C monitor every 10 min (read-only, CPU): probe/h3_monitor.py (progress, degeneration + GPUMIX flags) + probe/h3_pairs.py
# (pairing invariant vs h3_detect on the same GPU).  Logs to changes.md when the done count, the pairing tally or the flags
# change.  Prints H3_FAILED (failed unit), H3_PAIR_FAIL (pairing FAIL), H3_DEGEN (new flag), H3_ALL_DONE when every queued
# h3 unit is done (500 main units; 600 once h3_sadi is appended - restart the loop then).
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""; lastp=""; lastf=""
for i in $(seq 1 150); do
  mon=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/h3_monitor.py 2>&1 | tail -1)
  pairs=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/h3_pairs.py 2>&1 | tail -1)
  n=$(echo "$mon" | sed -n 's/^h3 done \([0-9]*\)\/[0-9]*.*/\1/p')
  m=$(echo "$mon" | sed -n 's/^h3 done [0-9]*\/\([0-9]*\).*/\1/p')
  ptally=$(echo "$pairs" | sed -n 's/^\(h3 pairs checked [^;]*\);.*/\1/p')
  flags=$(echo "$mon" | sed -n 's/.*| FLAGS \(\[.*\]\).*/\1/p')
  if { [ -n "$n" ] && [ "$n" != "$last" ] && [ "$n" != "0" ]; } || [ "$ptally" != "$lastp" ] || [ "$flags" != "$lastf" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] H3 progress (probe/h3_monitor.py): $mon || pairing (probe/h3_pairs.py): $(echo "$pairs" | cut -c1-1500)" >> $R/reserve/changes.md
    last=$n; lastp=$ptally
  fi
  echo "$(date +%T) $mon || $pairs"
  if echo "$mon" | grep -q "failed [1-9]"; then echo H3_FAILED; fi
  if echo "$pairs" | grep -q "FAIL [1-9]"; then echo H3_PAIR_FAIL; fi
  if [ -n "$flags" ] && [ "$flags" != "$lastf" ]; then echo "H3_DEGEN $flags"; fi
  lastf=$flags
  if [ -n "$n" ] && [ "$n" = "$m" ]; then echo "H3_ALL_DONE $n/$m"; exit 0; fi
  sleep 600
done
echo H3_LOOP_END
