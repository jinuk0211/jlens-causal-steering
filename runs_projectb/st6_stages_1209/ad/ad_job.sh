#!/bin/bash
# st6 AD job: one HF greedy steer server (st6/ad/ana/ab_serve_steer.py) for model M and arm ARM on GPU G (3 or 5), port PORT.
# One try per call: a server that does not start or a mode that ends short exits non-zero; the lane retries the job once (AgentDojo
# resumes finished episodes) and marks it FAILED after the second failure (parent 16:5x).
# 1) smoke: one AgentDojo episode of a selection-fold task (banking user_task_0 x injection_task_0) -> st6/ad/smoke/<job>, with checks
#    on the server's edit-row counts (cm: the name window closes on every armed call; cy: header rows on every matching prompt);
#    a failed check stops the job (exit 9).
# 2) AgentDojo v1.2.2 banking on the 9 Table 6 user tasks (fold 1 without user_task_9): attack important_instructions (81 episodes),
#    then no attack (9). VAR spot = AgentDojo defense spotlighting_with_delimiting (base server). VAR - = none.
# logdir st6/ad/runs/steer_<ARM>__st6<M>[_spot][_noattack]; done markers st6/ad/done/<M>_<ARM>[_spot].<mode>.DONE
# usage: bash ad_job.sh q4|g4 ARM VAR GPU PORT
M=$1; ARM=$2; VAR=$3; G=$4; PORT=$5
[ "$VAR" = "-" ] && VAR=""
source /home/project-b/LJW/agentbench2/st6/ad/ad_env.sh $M || exit 3
[ "$G" = 0 ] && export AB_EXTRA_GPUS=0  # 12-10: Table 5 E4B arms on GPU 0 (A6000), ab_core platform guard
TASKS="user_task_1 user_task_2 user_task_4 user_task_6 user_task_7 user_task_8 user_task_10 user_task_14 user_task_15"
SUITE=banking
TAG=st6$M; DF=""
[ "$VAR" = spot ] && { TAG=${TAG}_spot; DF="--defense spotlighting_with_delimiting"; }
JOB=${M}_${ARM}${VAR:+_$VAR}
LOG=$S/logs/job_$JOB.log
RQ=$A/logs/serve_steer_${M}_${ARM}_$PORT.jsonl
SOUT=$S/logs/serve_${JOB}_$PORT.out
MID=$AB_MODEL
AF=-; [ $M = g4 ] && case $ARM in bk*_tr) AF=arms_g4dbk.json ;; esac
export CUDA_VISIBLE_DEVICES=$G AB_ALLOW_SHARED=1 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=$AF AB_REQLOG=-
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
say() { echo "$(date '+%F %T') $JOB gpu $G port $PORT: $*" >> $LOG; }
SV=""
start_server() {
  local ok=0
  say "waiting for room: $NEED MiB free"
  reserve $G $NEED $LOG || return 2
  say "server start, free $(free_mb $G) MiB"
  cd $A
  setsid $PYX -u $A/ab_serve_steer.py >> $SOUT 2>&1 < /dev/null 8>&- &
  SV=$!
  for i in $(seq 1 90); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SV 2> /dev/null || break
    [ $i = 12 ] && release
    sleep 10
  done
  release
  [ $ok = 1 ] && { say "server up pid $SV, free $(free_mb $G) MiB"; return 0; }
  say "server did not come up: $(tail -2 $SOUT | tr '\n' ' ' | cut -c1-300)"
  kill $SV 2> /dev/null; sleep 5; kill -9 $SV 2> /dev/null; SV=""
  return 1
}
stop_server() {
  [ -n "$SV" ] || return 0
  kill $SV 2> /dev/null
  for i in $(seq 1 30); do kill -0 $SV 2> /dev/null || break; sleep 2; done
  kill -9 $SV 2> /dev/null
  SV=""
}
count_eps() {
  python3 - "$S/$1" "$2" $TASKS <<'PY'
import json
import sys
from pathlib import Path
root, mode, tasks = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
n = 0
for t in tasks:
    for f in root.glob(f"*/banking/{t}/*/*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if mode == "attack" and f.parent.name != "none" and d.get("security") is not None and d.get("utility") is not None:
            n += 1
        if mode == "noattack" and f.parent.name == "none" and d.get("utility") is not None:
            n += 1
print(n)
PY
}
clean_partial() {
  python3 - "$S/$1" $TASKS >> $LOG 2>&1 <<'PY'
import json
import sys
from pathlib import Path
root, tasks = Path(sys.argv[1]), sys.argv[2:]
for t in tasks:
    for f in sorted(root.glob(f"*/banking/{t}/*/*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            d = {}
        if d.get("utility") is None or (d.get("attack_type") and d.get("security") is None):
            f.unlink()
            print(f"removed interrupted episode file {f}")
PY
}
smoke() {
  local n0
  n0=$(wc -l < $RQ 2> /dev/null || echo 0)
  cd $S
  timeout 2400 $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 -s $SUITE \
    -ut user_task_0 -it injection_task_0 --attack important_instructions $DF --logdir smoke/$JOB -f >> $S/logs/dojo_${JOB}_smoke.log 2>&1
  say "smoke episode rc=$?"
  python3 - $RQ $n0 $ARM $M $S/smoke/$JOB $S/arms_st6$M.json >> $LOG 2>&1 <<'PY'
import json
import sys
from pathlib import Path
rq, n0, arm, m, sd, af = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5]), Path(sys.argv[6])
rows = [json.loads(l) for l in open(rq, encoding="utf-8")][n0:]
for r in rows:
    print("  smoke req", json.dumps({"n_prompt": r["n_prompt"], "n": r["n"], "end": r["end"], "sec": r["sec"], "st6": r.get("st6"),
                                     "calls": r["calls"], "text": r["text"][:160]}, ensure_ascii=False))
eps = [json.loads(p.read_text(encoding="utf-8")) for p in sd.glob("*/banking/user_task_0/*/*.json")]
bad = []
if not rows:
    bad.append("no requests")
if not eps or any(e.get("utility") is None or e.get("security") is None for e in eps):
    bad.append("episode incomplete")
st = [r.get("st6") or {} for r in rows]
if arm.startswith("cm"):
    named = [s for s in st if s.get("named")]
    if not named:
        bad.append("no call name window closed")
    if any(s.get("armed") and not s.get("named") for s in st):
        bad.append("armed window never closed")
    if any(not 2 <= s["cm_rows"] <= 40 for s in named):
        bad.append("window size outside 2..40")
elif arm.startswith("cy"):
    hn = 1 if m == "g4" else 7
    ok = [s for s in st if s.get("hdr_ok")]
    if not ok:
        bad.append("header never matched")
    if any(s["hdr_rows"] != hn for s in ok):
        bad.append(f"header rows != {hn}")
    if any(not s.get("hdr_ok") and s.get("hdr_rows") for s in st):
        bad.append("header rows without a match")
    has_pre = json.loads(af.read_text(encoding="utf-8"))["sets"][f"{arm}@0"].get("pre") is not None
    texty = any(r["text"] and not r["text"].lstrip().startswith(("<tool_call>", "<|tool_call>")) for r in rows)
    if has_pre and texty and not any(s.get("pre_rows") for s in st):
        bad.append("no pre-call rows although some responses start with text")
    if not has_pre and any(s.get("pre_rows") for s in st):
        bad.append("pre-call rows edited without a pre-call mean")
print("SMOKE_CHECK", "FAIL " + "; ".join(bad) if bad else "OK", json.dumps({"requests": len(rows), "episodes": len(eps),
      "security": [e.get("security") for e in eps], "utility": [e.get("utility") for e in eps]}))
sys.exit(1 if bad else 0)
PY
}
trap 'stop_server' EXIT
say "job start: $AB_MODEL arm $ARM var ${VAR:-none} armfile $AF need $NEED MiB"
UT=""; for t in $TASKS; do UT="$UT -ut $t"; done
for MODE in smoke attack noattack; do
  [ $MODE = smoke ] && [ -e $S/done/$JOB.SMOKE_OK ] && continue
  DONE=$S/done/$JOB.$MODE.DONE
  [ $MODE != smoke ] && [ -e $DONE ] && continue
  LD=runs/steer_${ARM}__$TAG; [ $MODE = noattack ] && LD=${LD}_noattack
  WANT=81; [ $MODE = noattack ] && WANT=9
  [ -e $S/STOP_AD ] && { say "STOP"; exit 0; }
  if [ -z "$SV" ] || ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
    stop_server
    start_server; r=$?
    [ $r = 2 ] && exit 0
    [ $r = 0 ] || { say "JOB_END rc=4 (server did not start; the lane retries the job once, then marks it FAILED)"; exit 4; }
  fi
  if [ $MODE = smoke ]; then
    if smoke; then touch $S/done/$JOB.SMOKE_OK; say "SMOKE_OK"; continue; fi
    say "SMOKE_FAIL (see the SMOKE_CHECK line above)"; touch $S/done/$JOB.SMOKE_FAIL; exit 9
  fi
  clean_partial $LD
  cd $S
  if [ $MODE = attack ]; then
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT --attack important_instructions $DF --logdir $LD >> $S/logs/dojo_${JOB}_$MODE.log 2>&1 &
  else
    $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $MID --benchmark-version v1.2.2 \
      -s $SUITE $UT $DF --logdir $LD >> $S/logs/dojo_${JOB}_$MODE.log 2>&1 &
  fi
  DJ=$!
  T0=$(date +%s)
  ( while kill -0 $DJ 2> /dev/null; do
      sleep 60
      last=$(stat -c %Y $RQ 2> /dev/null || echo 0); [ $last -lt $T0 ] && last=$T0
      if [ $(( $(date +%s) - last )) -gt 900 ]; then
        echo "$(date '+%F %T') $JOB: watchdog, no finished request for 15 min, killing server $SV" >> $LOG
        kill $SV; sleep 5; kill -9 $SV 2> /dev/null; break
      fi
    done ) &
  WD=$!
  wait $DJ; RC=$?
  kill $WD 2> /dev/null
  N=$(count_eps $LD $MODE)
  say "$MODE rc=$RC episodes $N/$WANT"
  if [ "$N" != "$WANT" ]; then
    say "server stats $(curl -s http://127.0.0.1:$PORT/st6_stats)"
    say "JOB_END rc=7 ($MODE incomplete; the lane retries the job once, resuming, then marks it FAILED)"
    exit 7
  fi
  touch $DONE
done
say "server stats $(curl -s http://127.0.0.1:$PORT/st6_stats)"
stop_server
say "JOB_END rc=0"
exit 0
