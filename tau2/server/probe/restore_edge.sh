#!/bin/bash
# Grid-edge withdrawal (h-04 11-18 10:0x): restored f_select/f_dose installed (tested), then austeer's selection s10 + its phase-E arm
# restored, f_austeer_s5 skipped "amendment withdrawn".  Run while no f_loop2 pass is active.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
C=$R/pilot/claims
S=$R/artifacts/f_selection
F=$R/artifacts/f_dose
st=$(date +%m%d_%H%M)
pgrep -af "^/home/project-b/LJW/tau2-steer/.venv/bin/python /home/project-b/LJW/tau2-steer/probe/f_(dose|select|monitor).py" && { echo "loop pass busy; abort"; exit 1; }
for f in f_dose.py f_select.py; do cp $R/probe/$f $R/probe/$f.edge_withdrawn && cp $R/tmp_pm2/$f $R/probe/$f.new && mv $R/probe/$f.new $R/probe/$f; done
[ -e $S/austeer.json ] && { echo "austeer.json exists - abort restore"; exit 1; }
cp $S/austeer.json.pre_edge_1118_0958 $S/austeer.json.tmp
$R/.venv/bin/python - <<PY
import json
p = "$S/austeer.json.tmp"
r = json.load(open(p))
r["notes"] = r.get("notes", []) + ["[GRID EDGE] selected at the weak edge of the tested range; reported, not extended",
    "grid-edge extension amendment (h-04 09:5x) withdrawn 10:0x before any extension unit ran; pre-registered selection kept"]
json.dump(r, open(p, "w"), indent=1)
PY
mv $S/austeer.json.tmp $S/austeer.json
n=0; for p in $C/*_f_austeer_s10.skip; do grep -q "held: edge extension pending" $p && rm -f $p && n=$((n+1)); done
mv $S/austeer.held.json $S/austeer.held.withdrawn_$st.json
k=0; for t in $(grep -E '^airline [0-9]+ f_austeer_s5$' $R/pilot/queue.txt | awk '{print $2}'); do
  u=airline_${t}_f_austeer_s5
  if [ -d $C/$u ] || [ -e $C/$u.skip ] || [ -e $R/tau2-bench/data/simulations/pilot/airline/f_austeer_s5/task_$t/results.json ]; then echo "kept $u"; continue; fi
  echo "$(date '+%m-%d %H:%M') amendment withdrawn (grid-edge extension, h-04 11-18 10:0x); not run" > $C/$u.skip; k=$((k+1))
done
[ -e $F/austeer_s5.edge ] && mv $F/austeer_s5.edge $F/austeer_s5.edge.withdrawn
echo "# WITHDRAWN 11-18 10:0x (h-04): the grid-edge extension amendment; f_austeer_s5 above is not run (.skip 'amendment withdrawn') and not used for selection" >> $R/pilot/queue.txt
echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] h-04 amendment (grid-edge extension, motivated by h-c4's edge flag) WITHDRAWN 09:5x before any extension unit was used; pre-registered selection kept: austeer's selection f_austeer_s10 restored (artifacts/f_selection/austeer.json from .pre_edge_1118_0958, + note '[GRID EDGE] selected at the weak edge of the tested range; reported, not extended'); its phase-E arm un-held ($n hold markers removed; austeer.held.withdrawn_$st.json); f_austeer_s5: $k unclaimed TRAIN units -> .skip 'amendment withdrawn' (none had started), artifacts/f_dose/austeer_s5.edge -> .edge.withdrawn, queue comment added. probe/f_select.py and probe/f_dose.py restored from .pre_edge (the edge versions kept as *.edge_withdrawn) with only these additions: f_dose keeps the narrowed R3 guard of the selection-determined skip (r3_base: only rungs on the live R3 chain; independent of edge rungs) + the F_POOL_DIR test hook; f_select labels 'amendment withdrawn' rungs ineligible and adds the descriptive [GRID EDGE] note at selection; no edge extensions for any method (tests test_fsel_pm and test_fdose_prune PASS on the restored code). Pool: live file back to v4.8 at 10:02 (w6 still on v4.9 until its next restart; harmless)" >> $R/reserve/changes.md
echo "restored: un-held $n, s5 skipped $k"
