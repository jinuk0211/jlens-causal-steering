#!/bin/bash
# vio loop queue 2 (PB_PLAN.md 11-30 18:1x): after V2 (s0v2), V3 (s0v3) = the set of s0vio6 or s0v2, whichever has the more negative
# pooled H - rH on the dev set (tie: s0vio6), edited at the decision span and the target-error results; GPU 0, dev units, base_r from E3r.
cd /home/project-b/LJW/agentbench2/ana || exit 1
H=/home/project-b/LJW/tau2-steer/.venv/bin/python
until [ -e pb/G0DONE_s0v2 ]; do [ -e pb/STOP_G0 ] && exit 0; sleep 30; done
SRC=$($H -c "
import re
def d(e):
    t = open(f'pb/rreport_{e}.md').read()
    m = re.search(r'^\| pooled \| [^|]+\| (-?[0-9.]+),', t, re.M)
    return float(m.group(1)) if m else 0.0
a, b = d('s0vio6'), d('s0v2')
print('s0v2' if b < a else 's0vio6')
")
echo "$(date '+%F %T') queue2: V3 source set $SRC" >> pb/logs/chain_next.log
[ -e pb/arms_s0v3.json ] || $H ab_pb.py armsspan $SRC:s0v3 >> pb/logs/chain_next.log 2>&1
[ -e pb/STOP_G0 ] && exit 0
[ -e pb/G0DONE_s0v3 ] || bash pb_lane_g0.sh s0v3 a6000 s0r
