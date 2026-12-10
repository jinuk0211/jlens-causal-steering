#!/bin/bash
# F-run monitor every 10 min (read-only, CPU): probe/f_monitor.py -> changes.md when the done count or the flags change.
# Once every phase S unit is finished or failed, probe/f_select.py runs once (artifacts/f_selection.json + changes.md line,
# F_SELECTION_DONE) and phase E is appended right away (h-04 20:05: f_detect + the chosen baselines on airline held-out 26 +
# retail 50; backup queue.pre_fE.txt; F_PHASE_E_APPENDED).  Prints F_FAILED / F_FLAG <flags> / F_ALL_DONE.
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
  if [ ! -e $R/artifacts/f_selection.json ] && CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/f_select.py --check > /dev/null 2>&1; then
    sel=$(CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/f_select.py 2>&1 | tail -1)
    echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F phase S SELECTION (probe/f_select.py, pre-registered rule + R4 ineligible degenerate strengths; artifacts/f_selection.json): $sel" >> $R/reserve/changes.md
    echo "F_SELECTION_DONE $sel"
    P=$R/pilot
    if $R/.venv/bin/python $R/probe/build_f_queue.py $P/queue.txt phase_e > $P/queue.fE.tmp; then
      ne=$(grep -cE '^(airline|retail) [0-9]+ f_' $P/queue.fE.tmp); ns=$(grep -cE '^(airline|retail) [0-9]+ f_' $P/queue.txt)
      cp $P/queue.txt $P/queue.pre_fE.txt && mv $P/queue.fE.tmp $P/queue.txt
      echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F phase E APPENDED (probe/build_f_queue.py phase_e; backup queue.pre_fE.txt): $((ne - ns)) units = $(grep '^# F-run phase E' $P/queue.txt | cut -c1-400)" >> $R/reserve/changes.md
      echo "F_PHASE_E_APPENDED $((ne - ns))"
    else
      rm -f $P/queue.fE.tmp
      echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] F phase E append FAILED (probe/build_f_queue.py phase_e); queue unchanged" >> $R/reserve/changes.md
      echo F_PHASE_E_FAILED
    fi
    sleep 600
    continue
  fi
  if [ -n "$n" ] && [ "$n" = "$m" ] && [ -e $R/artifacts/f_selection.json ]; then echo "F_ALL_DONE $n/$m"; exit 0; fi
  sleep 600
done
echo F_LOOP_END
