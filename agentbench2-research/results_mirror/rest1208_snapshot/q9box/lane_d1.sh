#!/bin/bash
# rest1208 16:3x dispatcher (lane_q9g.sh ends with "exec bash lane_d1.sh G"): first the deferred 9B set-fold-1 phases (H_s1, rH_s1 on the
# fold-0 tasks; lane_q9g_s1.sh) unless q9g/s1_cut exists, then the D1 jobs (lane_d1_jobs.sh; skip with STOP_D1).
G=$1; S=/workspace/pbq
[ -f $S/q9g/s1_cut ] || bash $S/lane_q9g_s1.sh $G
exec bash $S/lane_d1_jobs.sh $G
