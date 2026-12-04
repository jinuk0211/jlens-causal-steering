#!/bin/bash
# F-run loop v2 (replaces probe/f_loop.sh 11-18, h-04 "per-method selection and phase-E append (scheduling)"), every 10 min:
# probe/f_monitor.py -> changes.md when the done count or the flags change; probe/f_dose.py --apply (R1-R4);
# probe/f_select.py --per-method --apply (each method selected as soon as its own TRAIN rungs are resolved; phase E f_detect x 76
# at the first selection and each chosen strength x 76 appended at once; combined artifacts/f_selection.json at the end);
# probe/gpu2_retail_check.py --apply (GPU-2 retail memory rule, decided once).  Prints F_FAILED / F_FLAG / F_ALL_DONE.
R=/home/project-b/LJW/tau2-steer
cd $R/tau2-bench
last=""; lastf=""
for i in $(seq 1 300); do
  mon=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/f_monitor.py 2>&1 | tail -1)
  n=$(echo "$mon" | sed -n 's/^f done \([0-9]*\)\/[0-9]*.*/\1/p')
  m=$(echo "$mon" | sed -n 's/^f done [0-9]*\/\([0-9]*\).*/\1/p')
  flags=$(echo "$mon" | sed -n 's/.*| FLAGS \(\[.*\]\).*/\1/p')
  if { [ -n "$n" ] && [ "$n" != "$last" ] && [ "$n" != "0" ]; } || [ "$flags" != "$lastf" ]; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F progress (probe/f_monitor.py): $(echo "$mon" | cut -c1-3000)" >> $R/reserve/changes.md
    last=$n
  fi
  echo "$(date +%T) $mon"
  if echo "$mon" | grep -q "failed [1-9]"; then echo F_FAILED; fi
  if [ -n "$flags" ] && [ "$flags" != "$lastf" ]; then echo "F_FLAG $flags"; fi
  lastf=$flags
  dose=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/f_dose.py --apply 2>&1 | tail -1)
  echo "$(date +%T) $dose"
  if echo "$dose" | grep -q "| NEW:"; then
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F dose controller (probe/f_dose.py, h-04 R1-R4): $(echo "$dose" | cut -c1-2000)" >> $R/reserve/changes.md
  fi
  sel=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/f_select.py --per-method --apply 2>&1 | tail -1)
  echo "$(date +%T) $sel"
  echo "$sel" | grep -q "NEW" && echo "F_SELECTED $sel"
  rc=$(CUDA_VISIBLE_DEVICES= nice -n 10 $R/.venv/bin/python $R/probe/gpu2_retail_check.py --apply 2>&1 | tail -1)
  echo "$(date +%T) $rc"
  s=$(echo "$mon" | sed -n 's/.*, skipped \([0-9]*\),.*/\1/p')
  if [ -n "$n" ] && [ -n "$s" ] && [ $((n + s)) -ge "$m" ] && [ -e $R/artifacts/f_selection.json ]; then echo "F_ALL_DONE $n+$s/$m"; exit 0; fi
  sleep 600
done
echo F_LOOP_END
