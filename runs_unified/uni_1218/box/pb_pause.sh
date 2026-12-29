#!/bin/bash
# Pause the K least advanced pb_run workers of the PB job on PORT (SIGSTOP), so that the running episodes fit the KV cache.
# usage: pb_pause.sh pause PORT K | resume PORT. A one-shot timer resumes them after 40 min (client timeout is 60 min).
S=/workspace/uni; PORT=$2; F=$S/lanestate/paused_$PORT
case $1 in
  pause)
    [ -s $F ] && { echo "port $PORT: already paused: $(cat $F)"; exit 1; }
    M=""
    for p in $(pgrep -f "pb_run.py --api http://127.0.0.1:$PORT/v1"); do
      pp=$(ps -o ppid= -p $p | tr -d " "); tr "\0" " " < /proc/$pp/cmdline | grep -q "pb_run.py" || M="$M $p"
    done
    set -- $1 $2 $3 $M; [ $# = 4 ] || { echo "port $PORT: expected one master, got:$M"; exit 1; }
    M=$4; R=$(for c in $(pgrep -P $M); do echo "$(awk "/^wchar/{print \$2}" /proc/$c/io) $c"; done | sort -n)
    echo "port $PORT master $M, bytes sent per worker:"; echo "$R"
    P=$(echo "$R" | head -n $3 | awk "{print \$2}" | tr "\n" " ")
    echo "$P" > $F; kill -STOP $P; echo "paused: $P"
    setsid bash -c "sleep 2400; kill -CONT $P 2> /dev/null; rm -f $F" > /dev/null 2>&1 < /dev/null & ;;
  resume)
    [ -s $F ] || { echo "port $PORT: nothing paused"; exit 0; }
    kill -CONT $(cat $F); echo "resumed: $(cat $F)"; rm -f $F ;;
esac
