#!/bin/bash
# L9c resume on the vast 2080 Ti box (ne9/steer_am/L9C_RESUME.md): the registered 9B AM test, rows 133-672.
# Waits until X22 has finished (queue empty, no lane or server process, GPU idle for 10 minutes in a row), then runs
# ab_ne.py amwin l9t. Started by supervisor program l9c (autostart, so it resumes after a container restart); flock
# prevents a second copy. Stop before the start: touch ana/L9C_STOP. Remove /etc/supervisor/conf.d/l9c.conf when done.
cd /home/project-b/LJW/agentbench2/ana
mkdir -p ne9/steer_am logs
exec 9>ne9/steer_am/.l9c.lock
LG=logs/l9c_chain.log
say() { echo "$(date -u '+%F %T') $*" >> $LG; }
if ! flock -n 9; then say "lock held; another chain is running"; exit 0; fi
if [ -f ne9/steer_am/l9t_DONE_t80 ]; then say "l9t_DONE_t80 exists; nothing to do"; exit 0; fi
. /workspace/cross_env.sh
export CUDA_VISIBLE_DEVICES=0 AB_PLATFORM=t2080 AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a
export AB_NE=/home/project-b/LJW/agentbench2/ana/ne9
say "chain start (pid $$, PID1 started $(ps -p 1 -o lstart=))"

idle=0
last=""
while true; do
  [ -f L9C_STOP ] && { say "STOP (before the start)"; exit 0; }
  qn=$(grep -c . x22/queue.txt 2>/dev/null || true)
  procs=$(pgrep -f "x22_lan[e]\.sh|run_x22_slic[e]|ab_serve_stee[r]|x22_pre[p]|agentdojo\.scripts\.benchmar[k]" | wc -l)
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)
  apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | grep -c . || true)
  state="x22 queue ${qn:-missing}, x22 processes $procs, GPU used ${used} MiB, compute apps $apps"
  if [ "$qn" = "0" ] && [ "$procs" = "0" ] && [ "${used:-99999}" -lt 1500 ] && [ "$apps" = "0" ]; then idle=$((idle + 1)); else idle=0; fi
  key="$qn/$procs/$apps"
  if [ "$key" != "$last" ]; then say "waiting: $state"; last=$key; fi
  [ $idle -ge 10 ] && break
  sleep 60
done
say "X22 finished and the GPU has been idle for 10 minutes: $state"

for RB in 12 8 4; do
  [ -f ne9/steer_am/l9t_DONE_t80 ] && break
  say "worker start, batch rows $RB, rows so far $(cat ne9/steer_am/rows_l9t_*.jsonl 2>/dev/null | wc -l)"
  AB_ROWS_SUFFIX=_t80 AB_SEED_OFF=20000 AB_SEEDS=12 AB_STEER_ROWS=$RB $PYX -u ab_ne.py amwin l9t >> logs/l9c_amwin_t80.log 2>&1
  rc=$?
  say "worker end rc=$rc, batch rows $RB, rows so far $(cat ne9/steer_am/rows_l9t_*.jsonl 2>/dev/null | wc -l)"
  [ -f ne9/steer_am/l9t_DONE_t80 ] && break
  if tail -60 logs/l9c_amwin_t80.log | grep -qi "out of memory"; then say "out of memory at batch rows $RB"; continue; fi
  say "CHAIN_STOPPED worker rc=$rc (not an out-of-memory error; see logs/l9c_amwin_t80.log)"
  exit 1
done
if [ ! -f ne9/steer_am/l9t_DONE_t80 ]; then say "CHAIN_STOPPED out of memory even at batch rows 4"; exit 1; fi
python3 am9_report.py ne9/steer_am/arms_l9t.json ne9/steer_am/rows_l9t_w0.jsonl ne9/steer_am/rows_l9t_t80.jsonl > logs/l9c_report_forward.md 2>&1
say "L9C_DONE rows $(cat ne9/steer_am/rows_l9t_*.jsonl | wc -l); forward-check report in logs/l9c_report_forward.md (the verdict uses the judge)"
