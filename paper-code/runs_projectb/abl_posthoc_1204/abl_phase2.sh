#!/bin/bash
# Ablation phase 2 (12-04 06:5x). abl/STOP is set: every running abl lane exits after its current replay. Then, per GPU:
#   GPUs 1, 2: a new abl lane (abl_lane.sh, now stopping on abl/STOP2) takes the PB queues again.
#   GPUs 3, 4, 5: G12 AM half-strength test (A3, arms_g12h{a,b,c}.json) via g12am_job.sh htest a|b|c.
B=/home/project-b/LJW/agentbench2
A=$B/abl
LG=$A/logs/lanes.log
say() { echo "$(date '+%F %T') phase2: $*" >> $LG; }
lane_alive() { ps -eo args | grep -q "^bash abl_lane.sh $1 1860$1\$"; }
touch $A/STOP
say "STOP set; waiting for lanes to finish their current replay"
nxt() {  # nxt GPU
  local g=$1
  while lane_alive $g; do sleep 20; done
  case $g in
    1|2) cd $A && rm -f STOP2 && (setsid nohup bash abl_lane.sh $g 1860$g > logs/lane$g.out 2>&1 &); say "GPU $g: abl lane restarted" ;;
    3) say "GPU 3: G12 htest a"; bash $B/g12/ana/g12am_job.sh 3 htest a; say "GPU 3: htest a rc=$?" ;;
    4) say "GPU 4: G12 htest b"; bash $B/g12/ana/g12am_job.sh 4 htest b; say "GPU 4: htest b rc=$?" ;;
    5) say "GPU 5: G12 htest c"; bash $B/g12/ana/g12am_job.sh 5 htest c; say "GPU 5: htest c rc=$?" ;;
  esac
}
for g in 1 2 3 4 5; do ( nxt $g ) & done
wait
say "phase2 end"
