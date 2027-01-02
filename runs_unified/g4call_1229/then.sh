#!/bin/bash
# starts the given jobs on both GPUs when the running lanes have ended. usage: then.sh JOB...
W=/workspace/g4call; cd $W; exec 8> $W/then.lock; flock -n 8 || exit 1
until [ "$(grep -c 'lane end' logs/lane.log)" -ge 2 ]; do sleep 5; [ -e STOP ] && exit 0; done
for G in 0 1; do setsid nohup bash lane.sh $G "$@" > /dev/null 2>&1 8>&- < /dev/null & done
