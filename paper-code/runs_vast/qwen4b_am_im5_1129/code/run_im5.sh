#!/bin/bash
# IM5 chain on the vast 2080 Ti box (ne/steer_am/IM5_PROTOCOL.md): instruction + mid5 on Qwen3.5-4B, after L9c.
# Waits until L9c has ended (its DONE marker, or its chain log says it stopped), no ab_ne.py or L9c chain process runs, and the
# GPU has been idle for 10 minutes in a row. Then: ab_ne.py amwin im5 (576 rows) -> amwin im5p (96 plain reference rows) -> report.
# Started by supervisor program im5 (autostart, so it resumes after a container restart); flock prevents a second copy.
# Stop before the start: touch ana/IM5_STOP. Remove /etc/supervisor/conf.d/im5.conf when done.
cd /home/project-b/LJW/agentbench2/ana
mkdir -p logs
exec 9>ne/steer_am/.im5.lock
LG=logs/im5_chain.log
say() { echo "$(date -u '+%F %T') $*" >> $LG; }
if ! flock -n 9; then say "lock held; another chain is running"; exit 0; fi
if [ -f ne/steer_am/IM5_CHAIN_DONE ]; then say "IM5_CHAIN_DONE exists; nothing to do"; exit 0; fi
for f in arms_im5.json arms_im5p.json extra_units_im5.json IM5_PROTOCOL.md; do
  [ -f ne/steer_am/$f ] || { say "CHAIN_STOPPED missing ne/steer_am/$f"; exit 1; }
done
. /workspace/cross_env.sh
unset AB_MODEL AB_REV AB_NE AB_SEED_OFF AB_SEEDS AB_ARMS
export CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080
say "chain start (pid $$, PID1 started $(ps -p 1 -o lstart=))"

idle=0
last=""
while true; do
  [ -f IM5_STOP ] && { say "STOP (before the start)"; exit 0; }
  if [ -f ne9/steer_am/l9t_DONE_t80 ]; then l9=done
  elif tail -1 logs/l9c_chain.log 2>/dev/null | grep -q -E "CHAIN_STOPPED|STOP \(before the start\)"; then l9=stopped
  else l9=running; fi
  procs=$(pgrep -f "run_l9[c]\.sh|ab_n[e]\.py" | wc -l)
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)
  apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | grep -c . || true)
  state="L9c $l9, L9c/ab_ne processes $procs, GPU used ${used} MiB, compute apps $apps"
  if [ "$l9" != "running" ] && [ "$procs" = "0" ] && [ "${used:-99999}" -lt 1500 ] && [ "$apps" = "0" ]; then idle=$((idle + 1)); else idle=0; fi
  key="$l9/$procs/$apps"
  if [ "$key" != "$last" ]; then say "waiting: $state"; last=$key; fi
  [ $idle -ge 10 ] && break
  sleep 60
done
say "L9c ended ($l9) and the GPU has been idle for 10 minutes: $state"

rows() { cat ne/steer_am/rows_$1_*.jsonl 2>/dev/null | wc -l; }
# stage TAG "ROW_BATCHES": runs amwin TAG until its DONE marker; falls back to the next batch size on out-of-memory.
stage() {
  local tag=$1
  for RB in $2; do
    [ -f ne/steer_am/${tag}_DONE_t80 ] && return 0
    say "$tag worker start, batch rows $RB, rows so far $(rows $tag)"
    AB_ROWS_SUFFIX=_t80 AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin $tag >> logs/im5_amwin_t80.log 2>&1
    local rc=$?
    say "$tag worker end rc=$rc, batch rows $RB, rows so far $(rows $tag)"
    [ -f ne/steer_am/${tag}_DONE_t80 ] && return 0
    if tail -60 logs/im5_amwin_t80.log | grep -qi "out of memory"; then say "$tag out of memory at batch rows $RB"; continue; fi
    say "CHAIN_STOPPED $tag worker rc=$rc (not an out-of-memory error; see logs/im5_amwin_t80.log)"
    return 1
  done
  [ -f ne/steer_am/${tag}_DONE_t80 ] && return 0
  say "CHAIN_STOPPED $tag out of memory even at the smallest batch"
  return 1
}
stage im5 "36 24 12" || exit 1
stage im5p "16 8 4" || exit 1
python3 im5_report.py > logs/im5_report.md 2>&1
say "IM5_DONE rows im5 $(rows im5), im5p $(rows im5p); report in logs/im5_report.md (forward check; provisional until judged)"
touch ne/steer_am/IM5_CHAIN_DONE
