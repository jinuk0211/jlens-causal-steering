#!/bin/bash
# faster.sh now|after JOB... : now = stop my lanes and servers and start again with 28 workers; after = let the running job finish, then start the rest that way
W=/workspace/g4call; cd $W; M=$1; shift; export NS=32 WK=28
for r in $(ps -eo pid,args | awk '$2=="bash" && $3 ~ /then.sh$/{print $1}'); do kill $r; done
if [ $M = now ]; then
  for r in $(ps -eo pid,args | awk '$2=="bash" && $3=="lane.sh"{print $1}'); do kill $r; done
  for r in $(ps -eo pid,args | grep -E "arr_serve[.]py|pb_run[.]py" | awk '{print $1}'); do kill $r; done; sleep 4
  for r in $(ps -eo pid,args | grep -E "arr_serve[.]py|pb_run[.]py" | awk '{print $1}'); do kill -9 $r; done
  rm -rf claim/* done/*; rm -f logs/lane.log logs/serve_*.log logs/run_*.log logs/stats_* /home/project-b/LJW/uni/ab/ana/pb/runs/g4call_* /home/project-b/LJW/uni/ab/ana/pb/logs/serve_g4call_*
else
  touch STOP; until [ "$(grep -c stopped logs/lane.log)" -ge 2 ]; do sleep 3; done; rm -f STOP
fi
for G in 0 1; do setsid nohup bash lane.sh $G "$@" > /dev/null 2>&1 < /dev/null & done
echo "$(date '+%F %T') started $* with 28 workers" >> logs/lane.log
