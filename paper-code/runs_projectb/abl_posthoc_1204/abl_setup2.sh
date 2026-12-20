#!/bin/bash
B=/home/project-b/LJW/agentbench2
A=$B/abl
set -e
python3 $A/g12h_arms.py
python3 - <<'PY'
from pathlib import Path
p = Path("/home/project-b/LJW/agentbench2/g12/ana/g12am_job.sh")
s = p.read_text()
if "htest)" not in s:
    old = '  *) say "unknown step"; RC=2 ;;'
    assert s.count(old) == 1
    s = s.replace(old, '  htest)  # post-hoc A3 (12-04): arms_g12h<K>.json = g12t<K> at c x 0.5, no base arm\n'
                       '    G12_RBS="${G12_RBS:-24 16 8}" oom_loop $S/g12h$1_DONE logs/g12am_htest_$1.log $PYX -u ab_ne.py amwin g12h$1; RC=$? ;;\n' + old)
    p.write_text(s)
print("g12am_job.sh htest ok")
PY
bash -n $B/g12/ana/g12am_job.sh
sed -i 's|\[ -e \$A/STOP \] && { say "STOP"; break; }|[ -e $A/STOP2 ] \&\& { say "STOP2"; break; }|' $A/abl_lane.sh
grep -n 'STOP' $A/abl_lane.sh
bash -n $A/abl_lane.sh
cd $A && (setsid nohup bash abl_phase2.sh > logs/phase2.out 2>&1 &)
sleep 3
tail -2 $A/logs/lanes.log
