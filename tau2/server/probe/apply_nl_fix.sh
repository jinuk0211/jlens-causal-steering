#!/bin/bash
# Apply the NL-assertion deferral to the live pilot and restart w1-w3 (w4 belongs to fit_chain.sh).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
echo "- $(date '+%m-%d %H:%M') [tau2-pilot] pilot/pool.py: NL-assertion judge deferred (retail tasks with nl_assertions were infra errors, no OpenAI key; graded offline later). Restarting w1-w3 after their current unit; NL-error retail .failed markers moved to pilot/claims_failed_nl/ so they rerun. Backup pilot/pool.py.pre_nl." >> $R/reserve/changes.md
$R/.venv/bin/python $R/probe/patch_pool_nl.py $P/pool.py
$R/.venv/bin/python -c "import ast; ast.parse(open('$P/pool.py').read())" || { echo "PATCH BROKEN"; cp $P/pool.py.pre_nl $P/pool.py; exit 1; }
touch $P/STOP_w1 $P/STOP_w2 $P/STOP_w3
for w in w1 w2 w3; do
  while pgrep -u "$(id -u)" -f "$P/pool.py --worker $w\$" > /dev/null; do sleep 15; done
  echo "$(date +%T) $w stopped"
done
mkdir -p $P/claims_failed_nl
for f in $P/claims/retail_*_detect.failed; do
  [ -e "$f" ] || continue
  t=$(basename "$f" | cut -d_ -f2)
  if grep -h "Task $t failed after" $P/logs/w*.log | grep -q "Missing credentials"; then
    mv "$f" $P/claims_failed_nl/ && echo "requeued retail $t"
  else
    echo "kept $(basename $f) (not an NL credentials error)"
  fi
done
rm -f $P/STOP_w1 $P/STOP_w2 $P/STOP_w3
for w in w1 w2 w3; do
  (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &)
  sleep 20
done
echo "- $(date '+%m-%d %H:%M') [tau2-pilot] w1-w3 restarted with the NL deferral." >> $R/reserve/changes.md
echo "$(date +%T) NL_FIX_DONE"
