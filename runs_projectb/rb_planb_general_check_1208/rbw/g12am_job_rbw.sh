#!/bin/bash
# rbw copy (12-09, user allowed GPU 0 for rbw): forbidden list 1,2.
# G12AM step on one A6000, run by a lane (g4d_lane.sh, KIND am): bash g12am_job.sh GPU STEP [ARGS]
#   gen OFF N K   selection responses, seeds OFF..OFF+N-1 of both america prompts -> rows_g12gen_K.jsonl, g12gen_DONE_K
#   scan | dict   g12_am.py scan / dict
#   select        G4AM gate (selection responses: >= 20 leaks and >= 15 % by the forward check), then select + split;
#                 below the gate: GATE_STOP and the test jobs leave the queue
#   test K        ab_ne.py amwin g12tK (one third of the 14 conditions)
# Steps that generate retry with fewer rows per batch after an out-of-memory error.
G=$1; STEP=$2; shift 2
cd /home/project-b/LJW/agentbench2/g12/ana
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=g12 AB_MODEL=google/gemma-4-12B-it AB_REV=43c9d014b231474fa7212dbb48a762566c2b255d AB_NE=$PWD/ne12
S=ne12/steer_am
LG=logs/g12am_jobs.log
say() { echo "$(date '+%F %T') gpu $G $STEP $*" >> $LG; }
AB_FORBIDDEN_GPUS=1,2 bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused"; exit 3; }
oom_loop() {  # oom_loop DONEFILE LOG CMD...
  local done=$1 log=$2; shift 2
  for RB in ${G12_RBS:-24 16 8}; do
    [ -f $done ] && return 0
    say "rows/batch $RB"
    AB_STEER_ROWS=$RB "$@" >> $log 2>&1
    [ -f $done ] && return 0
    tail -60 $log | grep -qi "out of memory" || { say "failed (not out of memory), see $log"; return 1; }
    say "out of memory at $RB rows/batch"
  done
  return 1
}
say "start $*"
case $STEP in
  gen)
    AB_SEED_OFF=$1 AB_SEEDS=$2 AB_ROWS_SUFFIX=_$3 oom_loop $S/g12gen_DONE_$3 logs/g12am_gen_$3.log $PYX -u g12_am.py gen; RC=$? ;;
  scan|dict)
    $PYX -u g12_am.py $STEP >> logs/g12am_$STEP.log 2>&1; RC=$? ;;
  select)
    gate=$($PYX - <<'EOF'
import json, glob
rows = {}
for f in glob.glob("ne12/steer_am/rows_g12gen*.jsonl"):
    for line in open(f, encoding="utf-8"):
        r = json.loads(line); rows[(r["condition"], r["seed"])] = r
n = len(rows); k = sum(r["leak"] for r in rows.values())
print(f"{'GO' if n and k >= 20 and k / n >= 0.15 else 'STOP'} {k} {n}")
EOF
)
    say "gate (selection responses, forward check): $gate"
    case "$gate" in
      GO*) $PYX -u g12_am.py select >> logs/g12am_select.log 2>&1 && $PYX -u g12_am.py split >> logs/g12am_select.log 2>&1; RC=$? ;;
      *) echo "$gate" > $S/GATE_STOP
         flock g4d/queue.lock python3 -c "
q = 'g4d/queue.txt'
ls = [l for l in open(q).read().splitlines() if l.strip()]
keep = [l for l in ls if ' am test ' not in l]
open(q, 'w').write('\n'.join(keep) + ('\n' if keep else ''))
print(len(ls) - len(keep), 'AM test jobs removed')" >> $LG 2>&1
         RC=0 ;;
    esac ;;
  test)
    G12_RBS="${G12_RBS:-24 16 8}" oom_loop $S/g12t$1_DONE logs/g12am_test_$1.log $PYX -u ab_ne.py amwin g12t$1; RC=$? ;;
  htest)  # post-hoc A3 (12-04): arms_g12h<K>.json = g12t<K> at c x 0.5, no base arm
    G12_RBS="${G12_RBS:-24 16 8}" oom_loop $S/g12h$1_DONE logs/g12am_htest_$1.log $PYX -u ab_ne.py amwin g12h$1; RC=$? ;;
  xtest)  # post-hoc (12-04): amwin on arms_<TAG>.json
    G12_RBS="${G12_RBS:-24 16 8}" oom_loop $S/$1_DONE logs/g12am_xtest_$1.log $PYX -u ab_ne.py amwin $1; RC=$? ;;
  *) say "unknown step"; RC=2 ;;
esac
say "end rc=$RC"
exit $RC
