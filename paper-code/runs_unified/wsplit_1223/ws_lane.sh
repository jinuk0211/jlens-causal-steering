#!/bin/bash
# wsplit_1223 PB lane (supervisor program ws_lane<GPU>): takes jobs from $S/queue_ws.txt, one at a time on GPU $1.
#   line: ID MODEL ARM SF ARMFILE WINDOW [MODE]
#   WINDOW text = site prename with PB_PRENAME_MODE=precall: the last prompt row and the generated rows before the call opener
#          call = site inname (the arms file carries it in "sites"): rows from the call opener until the tool name is complete
#          both = the registered prename window (rows exist in uni_1218; only for a repeat on this box)
#   MODE   full (default) | step0 (PB_STEP0_ONLY=1: no pressure messages, the episode ends after step 0)
# Derived from uni_lane.sh (same model settings, same resume logic, up to 3 passes). Qwen only. The server file is not changed.
# Claim = mkdir $S/claim/ID; done = $S/done/ID; a job whose window and arms file do not match goes to $S/bad/ID. Stop: touch $S/STOP.
G=$1; S=/workspace/uni; A=$S/ab/ana; LG=$S/logs/ws_lane_g$G.log; PORT=$((18400 + G))
mkdir -p $S/claim $S/done $S/bad $S/logs $A/pb/runs $A/pb/logs
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
. $S/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PB_A=$A PB_DIR=$A/pb
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=$G
model_env() {
  unset PB_PRENAME_MODE PB_LMONLY PB_STEP0_ONLY
  case $1 in
    q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216 PB_LMONLY=1; W=8; NS=8; MEM=0.90 ;;
    q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_LMONLY=1; W=4; NS=4; MEM=0.95 ;;
    *) return 1 ;;
  esac
  export PB_DTYPE=float16
}
left() {  # left OUT FOLD: screen a6000 tasks of the fold without a clean row
  python - $A/pb/runs/$1.jsonl $A/pb/tasks.json $2 <<'PY'
import hashlib, json, os, sys
ok = set()
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0
     and (int(sys.argv[3]) < 0 or int(t["fold"]) == int(sys.argv[3]))]
print(sum(t["id"] not in ok for t in T))
PY
}
window_ok() {  # window_ok ARMFILE WINDOW ARM SF: the arms file must carry the site that the window needs
  python - $A/pb/$1 $2 $3 $4 <<'PY'
import json, sys
try:
    z = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception as e:
    print(f"cannot read {sys.argv[1]}: {e!r}"[:160]); sys.exit(0)
win, key = sys.argv[2], f"{sys.argv[3]}@{sys.argv[4]}"
sites = [x.get("edit") for x in z.get("sites", [])]
if win == "call":
    ok = sites == ["inname"] and key in z["sites"][0]["sets"]
elif win in ("text", "both"):
    ok = not sites and z.get("edit") == "prename" and key in z.get("sets", {})
else:
    ok = False
print("ok" if ok and "radd" not in z and z.get("op") == "shift" else f"window {win} does not fit the arms file (sites {sites}, edit {z.get('edit')}, op {z.get('op')}, set {key})")
PY
}
stats_line() {  # stats_line WINDOW: reads the /pb_stats JSON from $WS_STATS and says whether the window's rows were edited
  python - $1 <<'PY'
import json, os, sys
try:
    s = json.loads(os.environ.get("WS_STATS", ""))
except Exception:
    print("no stats"); sys.exit(0)
sr = s.get("site_rows", {})
win = sys.argv[1]
if win == "call":
    good = sr.get("inname", 0) > 0 and s.get("inname_opens", 0) > 0 and not sr.get("prename")
else:
    good = sr.get("prename", 0) > 0 and not sr.get("inname")
print(f"window {win} {'OK' if good else 'CHECK FAILED'}: site_rows {sr}, prename_reqs {s.get('prename_reqs')}, prename_stops {s.get('prename_stops')}, "
      f"inname_reqs {s.get('inname_reqs')}, inname_opens {s.get('inname_opens')}, inname_names {s.get('inname_names')}, requests {s.get('requests')}, "
      f"missed_edit_batches {s.get('missed_edit_batches')}, unmatched_reqs {s.get('unmatched_reqs')}")
PY
}
run_job() {  # ID MODEL ARM SF ARMFILE WINDOW [MODE]
  local ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 WIN=$6 MODE=${7:-full} OUT=uni_$1 TF SP i pass rc lf chk st
  if ! model_env $M; then say "$ID: model $M is not supported by this lane (Qwen only)"; touch $S/bad/$ID; return; fi
  chk=$(window_ok $AF $WIN $ARM $SF)
  if [ "$chk" != ok ]; then say "$ID: $chk"; touch $S/bad/$ID; return; fi
  case $MODE in full) ;; step0) export PB_STEP0_ONLY=1 ;; *) say "$ID: mode $MODE unknown"; touch $S/bad/$ID; return ;; esac
  local SRV="PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=prename PB_ARMFILE=$AF"
  [ "$WIN" = text ] && SRV="$SRV PB_PRENAME_MODE=precall"
  TF=$((1 - SF))
  for pass in 1 2 3; do
    [ -e $S/STOP ] && { say "STOP"; exit 0; }
    cd $A
    env $SRV PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=$MEM python -u pb_serve_v4.py >> $A/pb/logs/serve_$OUT.log 2>&1 &
    SP=$!
    for i in $(seq 1 180); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
      kill -0 $SP 2> /dev/null || break
      sleep 10
    done
    if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
      say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $A/pb/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 60; continue
    fi
    say "$ID server up ($M $ARM s$SF window $WIN mode $MODE, pid $SP) $(grep -h 'hooks\|engine up' $A/pb/logs/serve_$OUT.log | tail -1 | cut -c1-140)"
    python -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --subset screen --workers $W >> $A/pb/logs/run_$OUT.log 2>&1
    rc=$?
    st=$(curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats)
    echo "$st" >> $A/pb/logs/serve_$OUT.log
    export WS_STATS="$st"
    say "$ID $(stats_line $WIN)"
    unset WS_STATS
    kill $SP; wait $SP 2> /dev/null; sleep 10
    lf=$(left $OUT $TF)
    say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2>/dev/null) left $lf"
    [ "$lf" = 0 ] && break
  done
  touch $S/done/$ID
  say "$ID done"
}
say "lane start pid $$"
while true; do
  [ -e $S/STOP ] && { say "STOP"; exit 0; }
  job=""
  while read -r ID M ARM SF AF WIN MODE REST; do
    [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue; [ -e $S/bad/$ID ] && continue
    mkdir $S/claim/$ID 2> /dev/null || continue
    job="$ID $M $ARM $SF $AF $WIN ${MODE:-full}"; break
  done < $S/queue_ws.txt
  [ -z "$job" ] && { say "queue empty"; sleep 600; continue; }
  say "claim $job"
  run_job $job
done
