#!/bin/bash
# UNI role manager (12-19 23:3x KST, user: GPUs must never sit idle). Every 60 s: when no PB line is left to claim and a GPU listed in
# gpus_pb has had < 1000 MiB used for 3 checks in a row, move it from gpus_pb to gpus_x3 so the AD/AM lanes take it at once.
# Never moves a GPU back (the PC loop does that when new PB lines are queued). Stop: touch STOP or STOP_roles.
S=/workspace/uni; LG=$S/logs/uni_roles.log
echo $$ > $S/lanestate/uni_roles.pid
say() { echo "$(date '+%F %T') $*" >> $LG; }
declare -A idle
say "start pid $$"
while true; do
  [ -e $S/STOP ] || [ -e $S/STOP_roles ] && { say "stop"; exit 0; }
  left=0
  for q in queue_pb3.txt queue_pb2.txt queue_pb.txt; do
    while read -r id rest; do
      case "$id" in ''|\#*) continue ;; esac
      [ -e $S/done/$id ] || [ -d $S/claim/$id ] || left=$((left + 1))
    done < $S/$q
  done
  for G in $(cat $S/gpus_pb 2> /dev/null); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i $G | tr -d ' ')
    if [ "$left" -eq 0 ] && [ "$used" -lt 1000 ]; then idle[$G]=$(( ${idle[$G]:-0} + 1 )); else idle[$G]=0; fi
    if [ "${idle[$G]}" -ge 3 ]; then
      pb=$(tr ' ' '\n' < $S/gpus_pb | grep -vx "$G" | grep -v '^$' | tr '\n' ' ' | sed 's/ $//')
      x3=$( (cat $S/gpus_x3 2> /dev/null | tr ' ' '\n'; echo $G) | grep -v '^$' | sort -nu | tr '\n' ' ' | sed 's/ $//')
      echo "$pb" > $S/gpus_pb; echo "$x3" > $S/gpus_x3
      say "GPU $G idle with no PB line left: gpus_pb='$pb' gpus_x3='$x3'"
      idle[$G]=0
    fi
  done
  sleep 60
done
