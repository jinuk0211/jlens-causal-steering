#!/bin/bash
# PB loop queue 4 (PB_PLAN.md 11-30 20:1x): after E15 (s0nm), E16 (s0nmc) on GPU 0, dev units (lane a6000), base_r from E3r.
cd /home/project-b/LJW/agentbench2/ana || exit 1
until [ -e pb/G0DONE_s0nm ]; do [ -e pb/STOP_G0 ] && exit 0; sleep 30; done
[ -e pb/STOP_G0 ] && exit 0
[ -e pb/G0DONE_s0nmc ] || bash pb_lane_g0.sh s0nmc a6000 s0r
