#!/bin/bash
# Waits (max 2 h) until every H1 pool worker has exited ("queue finished"), then runs the zip-fix smoke on GPU 5.
R=/home/project-b/LJW/tau2-steer
for i in $(seq 1 240); do
  if ! pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null; then
    echo "$(date +%T) workers gone"
    sleep 20
    exec bash $R/probe/smoke_zip.sh 5
  fi
  sleep 30
done
echo "$(date +%T) SMOKE_WAIT_TIMEOUT"
