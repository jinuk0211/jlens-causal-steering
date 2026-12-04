#!/bin/bash
# J5 launch (h-04 11-19 GO J5): f_j5 units appended (phase S airline TRAIN 24 + phase E airline held-out 26 + retail 50 in hdetect
# order; backup queue.pre_j5.txt), workers w2-w4 (GPU 5) and w5-w6 (GPU 2) started on pool v4.14, f_loop2 restarted for monitoring.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
grep -qE '^airline [0-9]+ f_j5$' $P/queue.txt && { log "J5 launch aborted: f_j5 units already queued"; exit 1; }
cp $P/queue.txt $P/queue.pre_j5.txt
$R/.venv/bin/python - <<'PY' || { cp /home/project-b/LJW/tau2-steer/pilot/queue.pre_j5.txt /home/project-b/LJW/tau2-steer/pilot/queue.txt; exit 1; }
import json, os, sys
from pathlib import Path
R = Path("/home/project-b/LJW/tau2-steer")
sys.path.insert(0, str(R / "probe"))
import build_f_queue as b
q = R / "pilot/queue.txt"
text = q.read_text()
train = json.loads(b.MANIFEST.read_text())["splits"]["train_task_ids"]
nl = chr(10)
text = (text if text.endswith(nl) else text + nl) + ("# J5 phase S (h-04 11-19 GO J5; probe/j5, artifacts/j5_spec.json): airline TRAIN 24 x f_j5 = refusal-mass gate (L27-31, tau 0.1712) "
        "+ J-Servo native-margin veto at the <tool_call> commitment point (L20, m 7.67, cap 11.58, abstain above, <= 3 re-applications); pinned to owner GPUs" + nl)
text += "".join(f"airline {t} f_j5{nl}" for t in train)
text = b.phase_e_block(text, ["f_j5"], "J5 phase E (same tasks / order as the baselines' phase E)")
tmp = q.with_name("queue.j5.tmp")
tmp.write_text(text)
os.replace(tmp, q)
print("appended", sum(1 for ln in text.splitlines() if ln.endswith(" f_j5") and not ln.startswith("#")))
PY
n=$(grep -cE '^(airline|retail) [0-9]+ f_j5$' $P/queue.txt)
[ "$n" = "100" ] || { cp $P/queue.pre_j5.txt $P/queue.txt; log "J5 launch aborted: $n f_j5 units after append (expected 100); queue restored"; exit 1; }
for w in w2 w3 w4 w5 w6; do
  rm -f $P/STOP_$w
  if worker_pid $w > /dev/null; then continue; fi
  case $w in w5|w6) g=2 ;; *) g=5 ;; esac
  (cd $P && PILOT_GPU=$g nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); sleep 3
done
pgrep -u "$(id -u)" -f "^bash /home/project-b/LJW/tau2-steer/probe/f_loop2.sh" > /dev/null || (setsid nohup bash $R/probe/f_loop2.sh > $R/probe/logs/f_loop2.log 2>&1 < /dev/null &)
log "J5 LAUNCHED (h-04 GO J5; tests probe/logs/j5_repro_test.log + test_pool_f414.log PASS; smoke task 40: probe/logs/j5_smoke.log - finished, gate fired on 4/7 turns, the one gated write abstained (pre-margin -10.6), 0 caps / repeats; wiring smoke probe/logs/j5_smoke_wiring.log with a forced spec (cap 4x, m 1; smoke only) - the gated transfer was regenerated into a message, episode finished, 0 caps / repeats): 100 f_j5 units appended (phase S airline TRAIN 24 + phase E airline held-out 26 + retail 50; backup queue.pre_j5.txt), workers w2-w4 (GPU 5) and w5-w6 (GPU 2) started on pool v4.14 (f_j5 pinned to each task's f_detect owner GPU, Haiku user v4.1, no max_time), f_loop2 monitoring"
echo J5_LAUNCHED
