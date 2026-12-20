#!/bin/bash
# vio loop queue (PB_PLAN.md 11-30 17:4x): after E14 (s0vio6), V1 (s0v1) then V2 (s0v2) on GPU 0, dev units (lane a6000), base_r from E3r.
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/G0DONE_s0vio6 ]; do [ -e pb/STOP_G0 ] && exit 0; sleep 30; done
for E in s0v1 s0v2; do
  [ -e pb/STOP_G0 ] && exit 0
  [ -e pb/G0DONE_$E ] || bash pb_lane_g0.sh $E a6000 s0r
done
