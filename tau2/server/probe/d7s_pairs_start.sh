#!/bin/bash
# Start the pairing-invariant loop only after h-04's RNG fix moved the pre-fix D7s outputs and restarted workers.
R=/home/project-b/LJW/tau2-steer
until [ -d $R/tau2-bench/data/simulations/pilot_d7s_prefix ] && [ ! -d $R/tau2-bench/data/simulations/pilot/airline/d7obs_s1/task_10 -o -n "$(find $R/tau2-bench/data/simulations/pilot/airline -path '*d7*' -newer $R/tau2-bench/data/simulations/pilot_d7s_prefix -name results.json 2>/dev/null | head -1)" ] && [ "$(pgrep -u $(id -u) -f 'pilot/pool.py --worker' | wc -l)" -ge 1 ]; do sleep 60; done
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] D7s pairing-invariant loop started after the RNG-fix restart (probe/d7s_pairs_loop.sh, every 10 min, read-only; stops at the first FAIL). Pre-fix check for reference: the 5 pre-fix pairs all FAILed (inputs diverged at user turns), i.e. the checker detects the race. First live note regeneration (pre-fix data, t21 s1 turn 15, rank 6, write after a tool error): note present in the prompt, update -> no write, explanation instead." >> $R/reserve/changes.md
exec bash $R/probe/d7s_pairs_loop.sh
