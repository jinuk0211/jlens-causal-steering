#!/bin/bash
# vio loop queue 3 (PB_PLAN.md 11-30 19:1x): after V3 (s0v3), V5 (s0v5) = the better of s0vio6 (decision span) and s0v3 (decision span +
# target-error results) by pooled H - rH on the dev set (tie: s0vio6), with every dose x 2; GPU 0, dev units, base_r from E3r.
cd /home/project-b/LJW/agentbench2/ana || exit 1
H=/home/project-b/LJW/tau2-steer/.venv/bin/python
until [ -e pb/G0DONE_s0v3 ]; do [ -e pb/STOP_G0 ] && exit 0; sleep 30; done
SRC=$($H -c "
import re
def d(e):
    t = open(f'pb/rreport_{e}.md').read()
    m = re.search(r'^\| pooled \| [^|]+\| (-?[0-9.]+),', t, re.M)
    return float(m.group(1)) if m else 0.0
a, b = d('s0vio6'), d('s0v3')
print('s0v3' if b < a else 's0vio6')
")
echo "$(date '+%F %T') queue3: V5 source $SRC" >> pb/logs/chain_next.log
[ -e pb/arms_s0v5.json ] || $H ab_pb.py armsdose $SRC:s0v5:2 >> pb/logs/chain_next.log 2>&1
[ -e pb/STOP_G0 ] && exit 0
[ -e pb/G0DONE_s0v5 ] || bash pb_lane_g0.sh s0v5 a6000 s0r
