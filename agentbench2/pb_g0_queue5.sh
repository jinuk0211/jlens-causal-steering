#!/bin/bash
# PB loop queue 5 (PB_PLAN.md 11-30 22:4x): if E18 (s0nm64) passes the rule on the dev set, its confirmation on lane a5000 units with the
# same selection (arms copied to s0nm64c) and a fresh base_r on GPU 0.
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/G0DONE_s0nm64 ]; do [ -e pb/STOP_G0 ] && exit 0; sleep 30; done
if grep "^| pooled" pb/rreport_s0nm64.md | grep -q "| PASS"; then
  echo "$(date '+%F %T') queue5: E18 passed on dev, confirmation s0nm64c on lane a5000" >> pb/logs/chain_next.log
  [ -e pb/arms_s0nm64c.json ] || cp pb/arms_s0nm64.json pb/arms_s0nm64c.json
  [ -e pb/STOP_G0 ] && exit 0
  [ -e pb/G0DONE_s0nm64c ] || bash pb_lane_g0.sh s0nm64c a5000
else
  echo "$(date '+%F %T') queue5: E18 did not pass on dev, no confirmation" >> pb/logs/chain_next.log
fi
