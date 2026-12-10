#!/bin/bash
# rest1208 shim (16:3x): lane_d3.sh ends with "exec bash lane_q9f.sh 3" -> the v2 9B lane (D1 now runs after the 9B phases, via lane_d1.sh).
G=$1; S=/workspace/pbq
exec bash $S/lane_q9g.sh $G
