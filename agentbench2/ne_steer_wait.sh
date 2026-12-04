#!/bin/bash
# bash ne_steer_wait.sh MARKER BENCH TAG GPU SUFFIX : wait for a marker file, then run ne_steer.sh
until [ -f "$1" ]; do sleep 30; done
exec bash /home/project-b/LJW/agentbench2/ana/ne_steer.sh $2 $3 $4 $5
