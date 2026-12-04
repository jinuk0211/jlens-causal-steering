#!/bin/bash
# SADI option F deploy RESUME from step (c) (steps a/b done 18:46:18 by deploy_sadi.sh; that script was stopped while
# waiting for w4 because its 60-min timeout path could have started a second w4).  Same steps (c)-(e); waiting for a
# worker to stop has no time limit now (logged every 30 min) and never starts a duplicate.
# Original header: SADI option F deploy (h-04 approved, steps a-e): (a) guards + backups, (b) live backend <- tmp_sadifull, pool.py <- tmp_h3s (v3,
# per-GPU SADI slot), (c) STOP_w4, then the condition-3 token check (new live backend, h3_detect config, logged turns of finished
# h3_detect units, each on its original GPU: GPU 5 on w4's freed memory, GPU 2 next to w5) before any worker restarts on new code,
# (d) restart w4, rolling STOP_wN restarts of w1 w2 w3 (GPU 5) and w5 (GPU 2) between units, (e) once every worker runs the new
# code, append the 100 h3_sadi units.  Any failure before (e): restore both backups, restart the stopped worker on the old code,
# SADI dropped.  Log probe/logs/deploy_sadi.log.
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
B=$R/tau2-bench/src/tau2/agent/jlens_backend.py
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
SWAPPED=1
SWAP_TS=$(date -d "today 18:46:18" +%s)
rollback() {
  if [ -n "$SWAPPED" ]; then
    cp $R/probe/jlens_backend.py.pre_sadifull $B
    cp $P/pool.py.pre_sadi $P/pool.py
  fi
  if [ "$3" = restart ]; then rm -f $P/STOP_$1; start_worker $1; fi
  log "SADI deploy FAILED at: $2. Rolled back (backend and pool.py restored from the backups$([ "$3" = restart ] && echo ", $1 restarted on the old code")); SADI dropped under (b), no h3_sadi units queued"
  exit 1
}
start_worker() {
  if [ "$1" = w5 ]; then (cd $P && PILOT_GPU=2 nohup bash worker.sh w5 >> logs/w5.log 2>&1 < /dev/null &)
  else (cd $P && nohup bash worker.sh $1 >> logs/$1.log 2>&1 < /dev/null &); fi
}
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
stop_and_wait() {
  touch $P/STOP_$1
  local n=0
  while worker_pid $1 > /dev/null; do
    sleep 5
    n=$((n + 1))
    [ $((n % 360)) = 0 ] && log "SADI deploy: still waiting for $1 to finish its unit ($((n / 12)) min)"
  done
  return 0
}

[ "$(md5sum < $B | cut -c1-8)" = f549f999 ] && [ "$(md5sum < $P/pool.py | cut -c1-8)" = 2f2ea77f ] || { log "SADI deploy resume not started: live backend/pool are not the swapped versions"; exit 1; }
grep -qE " h3_sadi$" $P/queue.txt && { log "SADI deploy resume not started: queue already has h3_sadi units"; exit 1; }
log "SADI deploy: resumed at step (c) with probe/deploy_sadi_resume.sh (deploy_sadi.sh stopped while waiting for w4: its 60-min timeout path could have started a duplicate w4; the new wait has no limit). State unchanged: files swapped at 18:46, running workers on the old loaded code, STOP_w4 set, no h3_sadi units"

# (c) free GPU 5 memory with w4, then the condition-3 token check on both GPUs before any restart on the new code
stop_and_wait w4
log "SADI deploy (c): w4 stopped between units; condition-3 token check starting (new live backend, h3_detect config)"
cd $R/tau2-bench
PICK=$($R/.venv/bin/python - <<'PYEOF'
import glob, json
from pathlib import Path
R = Path("/home/project-b/LJW/tau2-steer")
out = {"5": [], "2": []}
for f in sorted((R / "pilot/h3_runs").glob("*_h3_detect.jsonl")):
    ev = [json.loads(x) for x in f.open()]
    if not any(e["event"] == "done" for e in ev):
        continue
    gpu = ev[0]["gpu"]
    d, t = f.stem.split("_")[:2]
    for tel in glob.glob(f"data/jlens-telemetry/pilot/{d}/h3_detect/{t}-*.jsonl"):
        recs = [json.loads(x) for x in open(tel)]
        cand = [r for r in recs if 80 <= len(r["generated_ids"]) <= 500 and len(r["input_ids"]) <= 10000]
        if cand and len(out[gpu]) < 3:
            out[gpu].append(f"{tel}:{cand[len(cand) // 2]['turn_index']}")
print(" ".join(",".join(v) if v else "-" for v in (out["5"], out["2"])))
PYEOF
)
P5=$(echo "$PICK" | cut -d' ' -f1); P2=$(echo "$PICK" | cut -d' ' -f2)
[ "$P5" != "-" ] && [ "$P2" != "-" ] && [ -n "$P5" ] && [ -n "$P2" ] || rollback w4 "(c) no finished h3_detect turns to check on both GPUs ($PICK)" restart
rm -f $R/probe/det_gpu2/dep5.json $R/probe/det_gpu2/dep2.json
DET_PROMPTS=$P5 CUDA_VISIBLE_DEVICES=5 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/det_gpu2.py dep5 > $R/probe/logs/det_deploy_5.log 2>&1 &
DET_PROMPTS=$P2 CUDA_VISIBLE_DEVICES=2 TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/det_gpu2.py dep2 > $R/probe/logs/det_deploy_2.log 2>&1 &
wait
RES=$($R/.venv/bin/python - <<'PYEOF'
import json
from pathlib import Path
R = Path("/home/project-b/LJW/tau2-steer")
rows, ok = [], True
for tag in ("dep5", "dep2"):
    f = R / "probe/det_gpu2" / f"{tag}.json"
    if not f.exists():
        print(f"FAIL {tag} missing"); raise SystemExit
    for r in json.load(open(f))["rows"]:
        same = r["ids"] == r["orig_ids"] and r["triggered"] == r["orig_triggered"]
        ok &= same
        rows.append(f"GPU {tag[-1]} {r['file'].split('/')[0]}/{r['file'].split('/')[1][:12]} t{r['turn']} ({r['prompt_tokens']} tok, {len(r['ids'])} gen) {'identical' if same else 'DIFFERENT'}")
print(("PASS " if ok else "FAIL ") + "; ".join(rows))
PYEOF
)
echo "$RES" | grep -q "^PASS" || rollback w4 "(c) condition-3 token check: $RES" restart
log "SADI deploy (c) condition-3 token check PASS (probe/logs/det_deploy_{5,2}.log; new live backend, h3_detect config, logged turns of finished H3 h3_detect units on their original GPU): ${RES#PASS }"

# (d) w4 back on the new code, then rolling restarts
rm -f $P/STOP_w4; start_worker w4; sleep 20
for w in w1 w2 w3 w5; do
  stop_and_wait $w
  rm -f $P/STOP_$w; start_worker $w; sleep 20
  log "SADI deploy (d): $w restarted on the new code"
done

# (e) every worker on the new code -> append the h3_sadi units
for w in w1 w2 w3 w4 w5; do
  pid=$(worker_pid $w) || { log "SADI deploy (e): $w not running, h3_sadi not appended"; exit 1; }
  st=$(stat -c %Y /proc/$pid)
  [ "$st" -ge "$SWAP_TS" ] || { log "SADI deploy (e): $w (pid $pid) predates the swap, h3_sadi not appended"; exit 1; }
done
cp $P/queue.txt $P/queue.pre_h3sadi.txt
$R/.venv/bin/python $R/probe/build_h3_queue.py $P/queue.pre_h3sadi.txt sadi > $P/queue.sadi.tmp || { log "SADI deploy (e): queue build failed"; rm -f $P/queue.sadi.tmp; exit 1; }
[ "$(grep -cE '^(airline|retail) [0-9]+ h3_sadi$' $P/queue.sadi.tmp)" = "100" ] || { log "SADI deploy (e): queue does not have 100 h3_sadi units"; rm -f $P/queue.sadi.tmp; exit 1; }
mv $P/queue.sadi.tmp $P/queue.txt
log "SADI deploy (e): all 5 workers (w1-w4 GPU 5, w5 GPU 2) run the new code (started after the swap); 100 h3_sadi units appended (backup queue.pre_h3sadi.txt), pinned to each task's owner GPU by the affinity rule, at most one SADI unit per GPU at a time (sadi_slot); h3 total 600"
echo "$(date +%T) DEPLOY_SADI_DONE"
