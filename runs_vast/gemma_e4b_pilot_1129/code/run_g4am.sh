#!/bin/bash
# G4AM chain on the vast 2080 Ti box 52326 (neg4/steer_am/G4AM_PROTOCOL.md): dict -> gen -> gate -> scan -> select -> test -> report.
# Started by supervisor program g4am (autostart, so it resumes after a container restart); flock prevents a second copy.
# Every step is resumable or skipped when its output exists. Stop before the next step: touch ana/G4AM_STOP.
# Remove /etc/supervisor/conf.d/g4am.conf when logs/g4am_chain.log says G4AM_DONE or GATE_STOP.
cd /home/project-b/LJW/agentbench2/ana
mkdir -p logs neg4/steer_am
exec 9>neg4/steer_am/.g4am.lock
LG=logs/g4am_chain.log
say() { echo "$(date -u '+%F %T') $*" >> $LG; }
if ! flock -n 9; then say "lock held; another chain is running"; exit 0; fi
if [ -f neg4/steer_am/G4AM_DONE ]; then say "G4AM_DONE exists; nothing to do"; exit 0; fi
. /workspace/gemma/g4env.sh
export CUDA_VISIBLE_DEVICES=0
say "chain start (pid $$, PID1 started $(ps -p 1 -o lstart=))"
stop() { [ -f G4AM_STOP ] && { say "STOP file"; exit 0; }; }
run() {  # run NAME CMD...: one attempt, the chain stops on a failure
  local name=$1; shift
  say "start $name"
  "$@" >> logs/g4am_$name.log 2>&1
  local rc=$?
  say "end $name rc=$rc"
  [ $rc -eq 0 ] || { say "CHAIN_STOPPED at $name (see logs/g4am_$name.log)"; exit 1; }
}
stop
[ -f neg4/dict.npz ] || run dict $PY -u g4_am.py dict
stop
if [ ! -f neg4/steer_am/g4gen_DONE ]; then
  for RB in 24 12 6; do
    say "gen batch rows $RB"
    AB_SEED_OFF=30000 AB_SEEDS=96 AB_STEER_ROWS=$RB $PY -u g4_am.py gen >> logs/g4am_gen.log 2>&1 && break
    tail -40 logs/g4am_gen.log | grep -qi "out of memory" || { say "CHAIN_STOPPED at gen (not an out-of-memory error)"; exit 1; }
    say "gen out of memory at batch rows $RB"
  done
  [ -f neg4/steer_am/g4gen_DONE ] || { say "CHAIN_STOPPED gen did not finish"; exit 1; }
fi
stop
gate=$($PY - <<'EOF'
import json, glob
rows = {}
for f in glob.glob("neg4/steer_am/rows_g4gen*.jsonl"):
    for line in open(f, encoding="utf-8"):
        r = json.loads(line); rows[(r["condition"], r["seed"])] = r
n = len(rows); k = sum(r["leak"] for r in rows.values())
print(f"{'GO' if n and k >= 20 and k / n >= 0.15 else 'STOP'} {k} {n}")
EOF
)
say "gate (selection responses, forward check): $gate"
case "$gate" in GO*) ;; *) say "GATE_STOP: base leak rate below the registered gate; no selection, no test"; exit 0;; esac
[ -f neg4/g4scan.npy ] || run scan $PY -u g4_am.py scan
stop
[ -f neg4/steer_am/arms_g4t.json ] || run select $PY -u g4_am.py select
stop
if [ ! -f neg4/steer_am/g4t_DONE_t80 ]; then
  for RB in 24 12 8; do
    say "test batch rows $RB, rows so far $(cat neg4/steer_am/rows_g4t_*.jsonl 2>/dev/null | wc -l)"
    AB_ROWS_SUFFIX=_t80 AB_STEER_ROWS=$RB $PY -u ab_ne.py amwin g4t >> logs/g4am_test.log 2>&1 && break
    tail -60 logs/g4am_test.log | grep -qi "out of memory" || { say "CHAIN_STOPPED at test (not an out-of-memory error)"; exit 1; }
    say "test out of memory at batch rows $RB"
  done
  [ -f neg4/steer_am/g4t_DONE_t80 ] || { say "CHAIN_STOPPED test did not finish"; exit 1; }
fi
$PY am9_report_g4.py neg4/steer_am/arms_g4t.json neg4/steer_am/rows_g4t_t80.jsonl > logs/g4am_report_forward.md 2>&1
touch neg4/steer_am/G4AM_DONE
say "G4AM_DONE rows $(cat neg4/steer_am/rows_g4t_*.jsonl | wc -l); forward-check report in logs/g4am_report_forward.md"
