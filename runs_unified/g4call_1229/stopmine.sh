#!/bin/bash
# stopmine.sh : stop the g4call lanes, runs and servers (rows, claims and logs stay)
for pat in 'bash lane[.]sh' 'g4call/venv/bin/python -u pb_run[.]py' 'g4call/venv/bin/python -u /home/project-b/LJW/uni/arr1228/srv/arr_serve[.]py'; do for r in $(ps -eo pid,args | grep -E "$pat" | awk '{print $1}'); do kill $r 2>/dev/null; done; done; sleep 4
for r in $(ps -eo pid,args | grep -E 'g4call/venv/bin/python -u (pb_run|/home/project-b/LJW/uni/arr1228/srv/arr_serve)[.]py' | awk '{print $1}'); do kill -9 $r 2>/dev/null; done; sleep 3
