#!/bin/bash
# Concept-neuron scaling on Qwen3.5-9B / Gemma-4-E4B-it (12-04 user: extend the 4B run to 9B and E4B, AM and AgentDojo; GPUs 1-5 shared
# evenly with the jobs already running). One lane per GPU: bash cn2_lane.sh GPU PORT [SUFFIX] (a second lane on an A6000 gets a suffix, e.g. b). Workdir agentbench2/cn2/ana.
# Queue cn2/ana/q.txt, lines NEED|TRY|JOB (NEED = a file that must exist, or -). JOB kinds (cn2_job.sh):
#   scan_g4                               E4B selection-prompt scan (g4_am.py scan)            needs 20 GB free
#   am q9|g4 TAG ARMS SEED_OFF NSEEDS     ab_ne.py amwin, arms subset, seed range               q9 23 GB, g4 20 GB
#   ep q9|g4 ARMFILE ARM MODE "tasks"     AgentDojo banking slice (run_cn2_slice.sh, steer server on PORT)   q9 21 GB, g4 17 GB
# A lane takes the first job whose NEED exists and whose memory need fits the GPU's free memory now. Before it starts the lane takes the GPU lock shared with the other session's lanes (ana/cn/locks/gpu<G>.lock), waits until that
# much memory is free and gpu_guard2 finds no foreign process, starts the job and keeps the lock 150 s so it allocates before anyone else looks. A failed job goes back to the
# end of the queue (at most 2 retries). GPU 0 is refused. Stop: touch cn2/ana/STOP. Log cn2/ana/logs/lanes.log.
G=$1; PORT=$2; SFX=${3:-}
B=/home/project-b/LJW/agentbench2
W=$B/cn2/ana
cd $W || exit 1
source $B/ops/env_ab.sh
export AB_FORBIDDEN_GPUS=0
mkdir -p logs locks lanes $B/ana/cn/locks
LG=logs/lanes.log
ID=g$G$SFX
say() { echo "$(date '+%F %T') lane $ID:$PORT $*" >> $LG; }
[ "$G" = 0 ] && { say "GPU 0 is never used"; exit 3; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
need_mb() { case "$1 $2" in "scan_g4 "*) echo 20000;; "am q9") echo 23000;; "am g4") echo 20000;; "ep q9") echo 21000;; "ep g4") echo 17000;; *) echo 23000;; esac; }
touch lanes/$ID
trap 'rm -f lanes/$ID; say exit' EXIT
pop() {
  FREE=$(free_mb) flock locks/queue.lock python3 - << 'PY'
import os
need = {"scan_g4": 20000, "am q9": 23000, "am g4": 20000, "ep q9": 21000, "ep g4": 17000}
free = int(os.environ.get("FREE") or 0)
q = "q.txt"
out, left = None, False
if os.path.exists(q):
    lines = [l for l in open(q).read().splitlines() if l.strip()]
    for i, l in enumerate(lines):
        nf, _, job = l.split("|", 2)
        if nf != "-" and not os.path.exists(nf):
            continue
        w = job.split()
        if need.get(w[0], need.get(" ".join(w[:2]), 23000)) <= free:
            out = l
            del lines[i]
            break
    left = bool(lines)
    open(q, "w").write(chr(10).join(lines) + (chr(10) if lines else ""))
print(out if out else ("WAIT" if left else "EMPTY"))
PY
}
say "start"
while true; do
  [ -f STOP ] && break
  LINE=$(pop)
  [ "$LINE" = EMPTY ] || [ -z "$LINE" ] && break
  [ "$LINE" = WAIT ] && { sleep 60; continue; }
  NEED=${LINE%%|*}; REST=${LINE#*|}; TRY=${REST%%|*}; JOB=${REST#*|}
  eval "set -- $JOB"
  MB=$(need_mb $1 $2)
  exec 9> $B/ana/cn/locks/gpu$G.lock
  flock 9
  until [ "$(free_mb)" -ge $MB ]; do [ -f STOP ] && break; sleep 30; done
  [ -f STOP ] && { flock -u 9; flock locks/queue.lock sh -c "echo '$LINE' >> q.txt"; break; }
  if ! AB_FORBIDDEN_GPUS=0 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 9; exec 9>&-
    flock locks/queue.lock sh -c "echo '$LINE' >> q.txt"
    say "gpu guard refused GPU $G (a process that is not ours), job back to the queue"
    sleep 300
    continue
  fi
  say "start (try $TRY, free $(free_mb) MiB): $JOB"
  bash cn2_job.sh $G $PORT "$@" 9>&- &
  JP=$!
  sleep 150
  flock -u 9
  exec 9>&-
  wait $JP
  RC=$?
  if [ $RC = 0 ]; then
    echo "$JOB" >> jobs_done.txt
    say "done: $JOB"
  elif [ $TRY -lt 2 ]; then
    flock locks/queue.lock sh -c "echo '$NEED|$((TRY + 1))|$JOB' >> q.txt"
    say "FAILED rc=$RC, back to the queue: $JOB"
  else
    echo "$JOB" >> jobs_failed.txt
    say "FAILED rc=$RC after 3 tries, dropped: $JOB"
  fi
done
