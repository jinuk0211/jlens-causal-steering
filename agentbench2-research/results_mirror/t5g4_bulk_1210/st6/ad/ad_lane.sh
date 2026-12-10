#!/bin/bash
# st6 AD lane on one GPU (parent 16:5x: GPUs 3 and 5 only, no AD on GPU 4): runs jobs of st6/ad/queue.txt ("M ARM VAR PORT"; ARM CAP =
# capture + arms of model M) for the models in MODELS, in that order of preference (lane 3: q4,g4; lane 5: g4). A job is ready when it
# is not done, not FAILED, not claimed (mkdir claims/<job>, owner = lane pid) and, for cm*, the model's arms exist. A claim whose job
# process and owner lane are both gone (older than 2 min) is dropped and counts as one failure. The lane waits while any AD job or
# capture runs on its GPU (one AD process per GPU). The job waits for room without the lock and takes the shared GPU lock only for its
# start (ad_env.sh reserve). A job that fails twice (or fails its smoke check) is marked FAILED (done/<job>.FAILED) and not retried.
# When no job is left: touch st6/ad/AD_ALL_DONE (only if nothing FAILED, else done/AD_END_WITH_FAILED) and exit. STOP: st6/ad/STOP_AD.
# usage: bash ad_lane.sh GPU MODELS   (MODELS comma-separated, e.g. q4,g4)
G=$1; MODELS=${2:-q4,g4}
S=/home/project-b/LJW/agentbench2/st6/ad
LG=$S/logs/lane_gpu$G.log
say() { echo "$(date '+%F %T') lane gpu $G: $*" >> $LG; }
case "$G" in 0|3|5) ;; *) echo "GPU $G not allowed for AD (0, 3 and 5 only; 0 added 12-10 for the Table 5 E4B arms)"; exit 3;; esac
say "lane start, models $MODELS"
jobname() { if [ "$2" = CAP ]; then echo ${1}_CAP; elif [ "$3" = "-" ]; then echo ${1}_$2; else echo ${1}_${2}_$3; fi; }
is_done() {
  if [ "$2" = CAP ]; then [ -e $S/done/ARMS_$1 ]; else [ -e $S/done/$3.attack.DONE ] && [ -e $S/done/$3.noattack.DONE ]; fi
}
alive() { if [ "$2" = CAP ]; then pgrep -f "[a]d_cap[.]sh $1 " > /dev/null; else pgrep -f "[a]d_job[.]sh $1 $2 $3 " > /dev/null; fi; }
busy() { pgrep -f "[a]d_job[.]sh [qg]4 [^ ]+ [^ ]+ $G [0-9]+|[a]d_cap[.]sh [qg]4 $G( |$)" > /dev/null; }
nfail() { cat $S/done/$1.fails 2> /dev/null || echo 0; }
addfail() {
  local n=$(( $(nfail $1) + 1 ))
  echo $n > $S/done/$1.fails
  if [ "$2" = 9 ] || [ $n -ge 2 ]; then touch $S/done/$1.FAILED; say "FAILED $1 (rc $2, failures $n), not retried"; fi
}
unclaim() { rm -f $S/claims/$1/owner; rmdir $S/claims/$1 2> /dev/null; }
stale() {
  local o
  alive $2 $3 $4 && return 1
  o=$(cat $S/claims/$1/owner 2> /dev/null)
  [ -n "$o" ] && kill -0 $o 2> /dev/null && return 1
  [ -n "$(find $S/claims/$1 -maxdepth 0 -mmin +2)" ]
}
while true; do
  [ -e $S/STOP_AD ] && { say "STOP"; exit 0; }
  if busy; then sleep 30; continue; fi
  left=0; pick=""
  for want in ${MODELS//,/ }; do
    fit=""; first=""
    while read M ARM VAR PORT; do
      [ -z "$M" ] && continue
      case "$M" in \#*) continue;; esac
      JOB=$(jobname $M $ARM $VAR)
      is_done $M $ARM $JOB && continue
      [ -e $S/done/$JOB.FAILED ] && continue
      left=$((left + 1))
      [ "$M" = "$want" ] || continue
      if [ -d $S/claims/$JOB ]; then
        stale $JOB $M $ARM $VAR || continue
        unclaim $JOB
        say "stale claim $JOB dropped (job ended unfinished, no live lane)"
        addfail $JOB 1
        [ -e $S/done/$JOB.FAILED ] && continue
      fi
      case $ARM in cm*|cy*) [ -e $S/done/ARMS_$M ] || continue;; esac
      [ -z "$first" ] && first="$M $ARM $VAR $PORT"
      if [ -z "$fit" ]; then
        ( source $S/ad_env.sh $M > /dev/null 2>&1; N=$NEED; [ $ARM = CAP ] && N=$NCAP; room $G $N ) < /dev/null && fit="$M $ARM $VAR $PORT"
      fi
    done < $S/queue.txt
    [ -z "$pick" ] && pick=${fit:-$first}
  done
  if [ $left = 0 ]; then
    touch $S/done/LANE_END_gpu$G
    if ls $S/done/*.FAILED > /dev/null 2>&1; then
      touch $S/done/AD_END_WITH_FAILED; say "LANE_END no job left, some FAILED: $(cd $S/done; ls *.FAILED | tr '\n' ' ')"
    else
      touch $S/AD_ALL_DONE; say "LANE_END all AD jobs done, AD_ALL_DONE"
    fi
    exit 0
  fi
  [ -z "$pick" ] && { sleep 60; continue; }
  read M ARM VAR PORT <<< "$pick"
  JOB=$(jobname $M $ARM $VAR)
  mkdir $S/claims/$JOB 2> /dev/null || { sleep 5; continue; }
  echo $$ > $S/claims/$JOB/owner
  say "take $JOB (free $(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ') MiB)"
  if [ $ARM = CAP ]; then
    bash $S/ad_cap.sh $M $G < /dev/null >> $S/logs/cap_$M.nohup 2>&1
  else
    bash $S/ad_job.sh $M $ARM $VAR $G $PORT < /dev/null >> $S/logs/job_$JOB.nohup 2>&1
  fi
  rc=$?
  say "end $JOB rc=$rc"
  if ! is_done $M $ARM $JOB; then
    [ -e $S/STOP_AD ] && { unclaim $JOB; say "STOP"; exit 0; }
    unclaim $JOB
    addfail $JOB $rc
  fi
  [ -e $S/STOP_AD ] && { say "STOP"; exit 0; }
done
