#!/bin/bash
Z=/home/project-b/LJW/uni/vecbase; ACT=24
kids() { local p; p=$(pgrep -o -u "$(id -u)" -f "pb_run.py .*--out vb_$1 " ) && pgrep -P "$p" -f "pb_run.py"; }
state() { for k in $(kids $1); do s=$(ps -o stat= -p $k 2>/dev/null); echo "$k ${s:0:1}"; done; }
resume_all() { for g in 3 4 5; do j=$(cat $Z/state/job_g$g 2>/dev/null); case $j in pb_q9_*) kids $j | xargs -r kill -CONT ;; esac; done; }
trap 'resume_all; exit 0' TERM INT
echo "$(date '+%F %T') pace start pid $$"
while true; do
  [ -e $Z/state/STOP_pace ] && break
  grep -E "^PB pb_q9_" $Z/queue_vb.txt | { while read -r _ i _; do [ -e $Z/done/$i ] || exit 1; done; } && break
  for g in 3 4 5; do
    j=$(cat $Z/state/job_g$g 2>/dev/null); case $j in pb_q9_*) ;; *) continue ;; esac
    L=$(grep loggers.py $Z/logs/serve_vb_$j.log 2>/dev/null | tail -1); [ -n "$L" ] || continue
    run=$(echo "$L" | grep -o 'Running: [0-9]*' | tr -dc 0-9); kv=$(echo "$L" | grep -o 'usage: [0-9]*' | tr -dc 0-9); gen=$(echo "$L" | grep -o 'generation throughput: [0-9]*' | tr -dc 0-9)
    S=$(state $j); on=$(echo "$S" | grep -vc ' T'); off=$(echo "$S" | grep -c ' T')
    if [ "$kv" -ge 62 ] && [ "$on" -gt $ACT ]; then k=$((on - ACT)); elif [ "$kv" -ge 66 ] && [ "$on" -gt 10 ]; then k=3; else k=0; fi
    if [ $k -gt 0 ]; then
      echo "$S" | grep -v ' T' | awk '{print $1}' | sort -n | tail -$k | xargs -r kill -STOP; echo "$(date '+%T') g$g $j kv $kv run $run gen $gen: pause $k of $on"
    elif [ "$off" -gt 0 ] && [ "$kv" -le 48 ]; then
      echo "$S" | grep ' T' | awk '{print $1}' | sort -n | head -2 | xargs -r kill -CONT; echo "$(date '+%T') g$g $j kv $kv run $run gen $gen: resume 2 of $off"
    fi
  done
  sleep 25
done
resume_all; echo "$(date '+%F %T') pace end"
