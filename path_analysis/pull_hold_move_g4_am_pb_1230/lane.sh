#!/bin/bash
# lane.sh am | pb : every step goes on where it stopped; only GPU 0, beside our own runs only (hold_common.guard)
cd "$(dirname "$0")"; . ./env.sh; export COLOCATE=LJW
case $1 in
  am) F=cptn_amg4.py; D=am_g4; S="likely:LIKELY_DONE score:SCORE_DONE choose:CHOOSE_DONE write:WRITE_DONE report:REPORT_DONE"; export FRAC=${FRAC:-.62};;
  pb) F=cptn_pbg4.py; D=pb_g4; S="fork:FORK_DONE score:SCORE_DONE choose:CHOOSE_DONE write:WRITE_DONE report:REPORT_DONE"; export FRAC=${FRAC:-.52};;
esac
mkdir -p $D
for x in $S; do
  n=${x%%:*}; w=${x##*:}
  for i in 1 2 3; do
    grep -q "$w" $D/$n.log 2>/dev/null && break
    [ -e STOP ] && { echo "$(date '+%F %T') stopped" >> $D/lane.log; exit 0; }
    echo "$(date '+%F %T') $n start $i" >> $D/lane.log
    $P $F --model=g4 $n >> $D/$n.log 2>&1; echo "$(date '+%F %T') $n end rc $?" >> $D/lane.log
  done
  grep -q "$w" $D/$n.log || { echo "$(date '+%F %T') FAILED at $n" >> $D/lane.log; exit 1; }
done
echo "$(date '+%F %T') ALL_DONE" >> $D/lane.log
