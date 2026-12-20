#!/bin/bash
# One cn2 job on one GPU (called by cn2_lane.sh): bash cn2_job.sh GPU PORT KIND ARGS...
#   scan_g4                               g4_am.py scan -> neg4/g4scan.npy (fp16, as the pilot)
#   am q9|g4 TAG ARMS SEED_OFF NSEEDS     ab_ne.py amwin TAG with AB_ARMS / AB_SEED_OFF / AB_SEEDS; rows ne*/steer_am/rows_TAG_s<SEED_OFF>.jsonl;
#                                         rows per batch 12, then 8, then 4 after an out-of-memory error
#   ep q9|g4 ARMFILE ARM MODE "tasks"     AgentDojo banking slice (run_cn2_slice.sh in cn2/dojo/ana, ab_serve_steer.py on PORT),
#                                         logdir cn2/dojo/runs/steer_<ARM>__cn2[_noattack]
# Models as the registered runs (r1203/run_1203.sh): fp16 (AB_PLATFORM=t2080, GPUs 1-5 in this copy of ab_core), shared GPUs allowed.
G=$1; PORT=$2; KIND=$3; shift 3
W=/home/project-b/LJW/agentbench2/cn2/ana
cd $W || exit 1
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=$G CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_FORBIDDEN_GPUS=0 PYTHONDONTWRITEBYTECODE=1
model() {
  if [ "$1" = q9 ]; then
    export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NE=$W/ne9
  else
    export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NE=$W/neg4 AB_NN=10240 AB_NL=42
  fi
}
case $KIND in
scan_g4)
  model g4
  [ -e neg4/g4scan.npy ] && exit 0
  $PYX -u g4_am.py scan >> logs/scan_g4.log 2>&1
  ;;
am)
  M=$1; TAG=$2; ARMS=$3; SO=$4; NS=$5
  model $M
  LOGF=logs/amwin_${TAG}_${ARMS//,/_}_s$SO.log
  for RB in 12 8 4; do
    AB_STEER_ROWS=$RB AB_ARMS=$ARMS AB_SEED_OFF=$SO AB_SEEDS=$NS AB_ROWS_SUFFIX=_s${SO}_${ARMS//,/_} $PYX -u ab_ne.py amwin $TAG >> $LOGF 2>&1
    RC=$?
    [ $RC = 0 ] && exit 0
    tail -n 80 $LOGF | grep -qi "out of memory" || exit $RC
    echo "$(date '+%F %T') out of memory at $RB rows per batch" >> $LOGF
  done
  exit 9
  ;;
ep)
  M=$1; AF=$2; ARM=$3; MODE=$4; TASKS=$5
  AB_ARMFILE=$AF bash /home/project-b/LJW/agentbench2/cn2/dojo/ana/run_cn2_slice.sh $M $ARM $PORT $G banking $MODE "$TASKS"
  ;;
*)
  echo "unknown kind $KIND" >&2
  exit 2
  ;;
esac
