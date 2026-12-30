#!/bin/bash
# lane.sh GPU : takes the next open job of queue.txt whose input is there; only on a card without any other process
cd "$(dirname "$0")"; . ./env.sh; export CUDA_VISIBLE_DEVICES=$1; mkdir -p state logs
say() { echo "$(date '+%F %T') gpu $1 ${*:2}" >> logs/lane.log; }
idle() { u=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1); [ "$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -c "$u")" = 0 ]; }
ready() { case "$1 $2" in
  "pb q4"|"pb q9"|"pb g4") [ -e state/pbfork_$2.done ] ;;
  "ampull g4") [ -e state/amfork_g4.done ] ;;
  *) true ;; esac; }
end() { if grep -q $3 logs/$1_$2.log; then touch state/$1_$2.done; say $G "done $1 $2"; else echo x >> state/$1_$2.fail; say $G "FAILED $1 $2"; fi; rmdir state/$1_$2.claim; }
G=$1
if [ -n "$2" ]; then while kill -0 $2 2>/dev/null; do sleep 4; done; end $3 $4 ${3^^}_DONE; fi  # lane.sh GPU PID JOB MODEL: takes over a running job
while [ ! -e STOP ]; do
  left=0; ran=0
  while read -r c m; do
    [ -z "$c" ] && continue; [ -e state/${c}_$m.done ] && continue; left=1
    [ "$(cat state/${c}_$m.fail 2>/dev/null | wc -l)" -ge 2 ] && continue
    ready $c $m || continue
    mkdir state/${c}_$m.claim 2>/dev/null || continue
    until idle $1; do say $1 "card is used by someone, waiting"; sleep 60; [ -e STOP ] && exit; done
    say $1 "start $c $m"; ran=1; g=logs/${c}_$m.log
    export CELLS=$([ $m = g4 ] && echo am_g4cells || echo am9_more)
    case $c in
      pbfork) $VPY lens33_fork.py --model=$m pb >> $g 2>&1; w=PBFORK_DONE ;;
      amfork) $PY lens33_fork.py --model=g4 amrows >> $g 2>&1 && $VPY lens33_fork.py --model=g4 am >> $g 2>&1; w=FORK_DONE ;;
      *) $PY lens33.py --model=$m $c >> $g 2>&1; w=${c^^}_DONE ;;
    esac
    end $c $m $w; break
  done < queue.txt
  [ $left = 0 ] && { say $1 ALL_DONE; exit; }
  [ $ran = 0 ] && sleep 20
done
