#!/bin/bash
# SADI option F deploy (h-04 approved, steps a-e): (a) guards + backups, (b) live backend <- tmp_sadifull, pool.py <- tmp_h3s (v3,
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
SWAPPED=""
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
  for i in $(seq 1 720); do
    worker_pid $1 > /dev/null || return 0
    sleep 5
  done
  return 1
}

# (a) guards and backups
grep -q "^SADI_FULL PASS" $R/probe/logs/sadi_full_equiv.log || { log "SADI deploy not started: SADI_FULL did not pass"; exit 1; }
grep -q "POOL_H3S_TESTS PASS" $R/probe/logs/test_pool_h3s.log || { log "SADI deploy not started: pool v3 tests did not pass"; exit 1; }
grep -qE " h3_sadi$" $P/queue.txt && { log "SADI deploy not started: queue already has h3_sadi units"; exit 1; }
cmp -s $P/pool.py $R/tmp_h3/pool.py || { log "SADI deploy not started: live pool.py is not the tested v2"; exit 1; }
T=$(mktemp -d)
cp $B $T/jb.py && $R/.venv/bin/python $R/probe/patch_backend_sadifull.py $T/jb.py > /dev/null && cmp -s $T/jb.py $R/tmp_sadifull/src/tau2/agent/jlens_backend.py \
  || { log "SADI deploy not started: live backend + patch != the tested tmp_sadifull backend"; exit 1; }
cp $P/pool.py $T/pool.py && $R/.venv/bin/python $R/probe/patch_pool_h3s.py $T/pool.py > /dev/null && cmp -s $T/pool.py $R/tmp_h3s/pool.py \
  || { log "SADI deploy not started: live pool + v3 patch != the tested tmp_h3s pool"; exit 1; }
diff -r -q -x __pycache__ $R/tau2-bench/src $R/tmp_sadifull/src | grep -v "jlens_backend.py" | grep -q . && { log "SADI deploy not started: tmp_sadifull differs beyond the backend"; exit 1; }
rm -rf $T
for w in w1 w2 w3 w4 w5; do worker_pid $w > /dev/null || { log "SADI deploy not started: worker $w is not running"; exit 1; }; done
cp $B $R/probe/jlens_backend.py.pre_sadifull
cp $P/pool.py $P/pool.py.pre_sadi
log "SADI deploy (a): guards ok (SADI_FULL PASS 7/7, pool v3 tests PASS, live backend/pool + patches == tested tmp copies); backups probe/jlens_backend.py.pre_sadifull ($(md5sum < $B | cut -c1-8)) and pilot/pool.py.pre_sadi ($(md5sum < $P/pool.py | cut -c1-8))"

# (b) swap the files (running workers keep the modules they already loaded)
cp $R/tmp_sadifull/src/tau2/agent/jlens_backend.py $B && cp $R/tmp_h3s/pool.py $P/pool.py
SWAPPED=1
cmp -s $B $R/tmp_sadifull/src/tau2/agent/jlens_backend.py && cmp -s $P/pool.py $R/tmp_h3s/pool.py || rollback w4 "(b) file swap verification" norestart
SWAP_TS=$(date +%s)
log "SADI deploy (b): live jlens_backend.py = tmp_sadifull copy ($(md5sum < $B | cut -c1-8); diff probe/logs/sadifull.diff: official SADI active turn -> one full-prompt forward), pilot/pool.py = tmp_h3s v3 ($(md5sum < $P/pool.py | cut -c1-8); diff probe/logs/pool_h3s.diff: per-GPU SADI slot); running workers still on the loaded old code"

# (c) free GPU 5 memory with w4, then the condition-3 token check on both GPUs before any restart on the new code
stop_and_wait w4 || rollback w4 "(c) w4 did not stop within 60 min" restart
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
  stop_and_wait $w || { log "SADI deploy (d): $w did not stop within 60 min; deploy paused before appending h3_sadi (backend/pool stay swapped; workers on mixed code; no SADI units queued)"; exit 1; }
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
