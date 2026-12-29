#!/bin/bash
S=/workspace/pbq; cd $S
for p in $(ps -eo pid,args | awk '/bash (\/workspace\/pbq\/)?lane_q9g.sh [0-3]$/ {print $1}'); do kill -9 $p; echo "killed lane $p"; done
for p in $(ps -eo pid,args | awk '/pb_run.py/ && !/awk/ {print $1}'); do kill $p 2>/dev/null; done
for p in $(ps -eo pid,args | awk '/pb_serve_v4.py/ && !/awk/ {print $1}'); do kill $p 2>/dev/null; done
sleep 15
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
python3 mk_p3.py
echo "$(date '+%F %T') 13319 stopped (2 in-flight H tasks killed, redone on project-b); p3 lists written" >> logs/setup.log
