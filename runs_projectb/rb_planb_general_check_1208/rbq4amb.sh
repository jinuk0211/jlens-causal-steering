#!/bin/bash
# rbq4amb (12-10, user: Table 1 Qwen3.5-4B Agentic Misalignment base cell, GPUs 0, 3, 4, 5): the unedited arm of the general check on
# the same six conditions, seeds 30000-30015 and budget as rbq4am (U0, GPU 5) and cnam (cn256 / r1_cn256, GPU 3), all A6000, same
# command as rbam.sh's q4 jobs (ab_ne.py amwin, AB_PLATFORM=projectb). Spec ne/steer_am/arms_rbq4amb.json = arms_rbq4am.json with the
# single arm base (null). Seeds split over the four GPUs (4 each). Rows ne/steer_am/rows_rbq4amb_rb_g<G>.jsonl. Log rb/logs/rbq4amb.log.
B=/home/project-b/LJW/agentbench2
R=$B/rb
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$R/logs/rbq4amb.log
say() { echo "$(date '+%F %T') rbq4amb: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
run() {
  local G=$1 OFF=$2
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  if [ "$(free_mb $G)" -lt 22500 ] || ! AB_FORBIDDEN_GPUS=none bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    say "GPU $G refused (free $(free_mb $G) MiB or guard2)"; flock -u 8; exec 8>&-; return 3
  fi
  say "GPU $G start seeds $OFF-$((OFF + 3)) (free $(free_mb $G) MiB)"
  (cd $B/ana && source $B/ops/env_ab.sh && export AB_PLATFORM=projectb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID \
     PYTHONDONTWRITEBYTECODE=1 && CUDA_VISIBLE_DEVICES=$G AB_FORBIDDEN_GPUS=1 AB_ROWS_SUFFIX=_rb_g$G AB_STEER_ROWS=12 AB_ARMS=base \
     AB_SEED_OFF=$OFF AB_SEEDS=4 exec $HPY -u ab_ne.py amwin rbq4amb >> $R/logs/amwin_rbq4amb_g$G.log 2>&1) 8>&- &
  local jp=$!
  sleep 90
  flock -u 8; exec 8>&-
  wait $jp
  local rc=$?
  say "GPU $G seeds $OFF-$((OFF + 3)) rc=$rc"
  return $rc
}
say "start"
run 0 30000 & sleep 5
run 3 30004 & sleep 5
run 4 30008 & sleep 5
run 5 30012 &
wait
n=$(cat $B/ana/ne/steer_am/rows_rbq4amb_rb_g*.jsonl 2> /dev/null | wc -l)
say "rows $n/96"
[ "$n" = 96 ] && say "RBQ4AMB_DONE"
