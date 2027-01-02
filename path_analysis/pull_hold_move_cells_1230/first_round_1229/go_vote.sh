#!/bin/bash
# both cards of the box. usage: go_vote.sh score|write SHARD N
cd /home/project-b/LJW/cptn_1224 || exit 1
for G in 0 1; do setsid nohup bash lane_vote.sh $G "$@" > /dev/null 2>&1 < /dev/null & done
