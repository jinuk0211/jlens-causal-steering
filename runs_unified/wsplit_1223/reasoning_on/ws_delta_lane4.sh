#!/bin/bash
# wsplit_1223 PB lane v4 on delta (2026-12-23 18:0x KST): v3 plus MODE step0thinkh/fullthinkh (server $W/pb_serve_think_hist.py:
# thinking mode with each response's thinking given back as reasoning_content, so Qwen3.5's template keeps it in the history of the
# tool-use turns). Reads only $W/queue_ws_thinkh.txt. No takeover argument. Logs the think_* history counts after each pass. v3 text follows.
# wsplit_1223 PB lane v3 on delta (2026-12-23 17:0x KST): v2 plus MODE step0think/fullthink (server $W/pb_serve_think.py: Qwen3.5
# thinking mode on, the harness sees the text after </think>; PB_MAXTOK 8192) and the base arm (ARM base, SF = the task fold to run,
# ARMFILE -). Queues: $W/queue_ws_think.txt, then queue_ws.txt, then queue_ws_keep.txt. $2 = pid of the v2 lane of this GPU: v3 waits
# until v2 finds its queue empty (no running job is stopped), stops it (STOP_g<G>), waits for it to exit, clears claims of its own GPU
# left without a done marker, then takes over. v2 text follows.
# wsplit_1223 PB lane v2 on delta (2026-12-23 16:3x KST): v1 plus MODE step0keep/fullkeep (runner $W/pb_run_keep.py: plain-text
# responses that the official executor rejects for their format stay in the history before the official error message) and a second
# queue $W/queue_ws_keep.txt that only v2 reads. $2 = pid of the v1 lane of this GPU: v2 waits until v1 has found its queue empty,
# then stops it (STOP_g<G>), waits for it to exit and takes over. v1 text follows.
# wsplit_1223 PB lane on delta (2026-12-23 KST): the branch's ws_lane.sh (window-split-20261223, e36efb15) with the delta
# environment of uni_delta_lane.sh (env_ab.sh, ontoloop/.venv python, CUDA_DEVICE_ORDER=PCI_BUS_ID, setsid server, GPU guard,
# pb_left resume rule). Same model settings (W, NS, MEM, fp16) as the registered ps1 runs. GPU $1 must be 4 or 5 (the user gave 4, 5).
#   queue line: ID MODEL ARM SF ARMFILE WINDOW [MODE]
#   WINDOW text = site prename with PB_PRENAME_MODE=precall; call = site inname (from the arms file's "sites")
#   MODE   full (default) | step0 (PB_STEP0_ONLY=1)
# Queue $W/queue_ws.txt; claim = mkdir $W/claim/ID, done = $W/done/ID, a job whose window and arms file do not match -> $W/bad/ID.
# A job starts only when the GPU has no compute process and >= 45000 MiB free. Stop: touch $W/STOP or $W/STOP_g<G>.
G=$1; S=/home/project-b/LJW/uni; W=$S/wsplit; A=$S/ab/ana; LG=$W/logs/ws_lane_g$G.log; PORT=$((18600 + G))
PY=/home/project-b/LJW/ontoloop/.venv/bin/python
case $G in 4|5) ;; *) echo "ws lane: GPU must be 4 or 5"; exit 2 ;; esac
mkdir -p $W/claim $W/done $W/bad $W/logs $W/fail $A/pb/runs $A/pb/logs
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
gpu_idle() {
  local uuid n f
  uuid=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $G | tr -d ' ')
  n=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | tr -d ' ' | grep -c "$uuid")
  f=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ')
  [ "$n" = 0 ] && [ "$f" -ge 45000 ]
}
model_env() {
  source /home/project-b/LJW/agentbench2/ops/env_ab.sh
  unset PB_PRENAME_MODE PB_LMONLY PB_STEP0_ONLY
  case $1 in
    q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216 PB_LMONLY=1; WK=8; NS=8; MEM=0.90 ;;
    q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_LMONLY=1; WK=4; NS=4; MEM=0.95 ;;
    *) return 1 ;;
  esac
  export PB_DTYPE=float16 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
  export PB_A=$A PB_DIR=$A/pb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G
}
pb_left() {  # OUT FOLD: tasks of the fold without a finished row (uni_delta_lane.sh rule, limit 0)
  $PY - $A/pb/runs/$1.jsonl $A/pb/tasks.json $2 <<'PY'
import hashlib, json, os, re, sys
ok, errs, pre = set(), {}, {}
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
        else:
            errs.setdefault(r["pb"]["task"], []).append((r["error"].strip().splitlines() or [""])[-1])
            pre.setdefault(r["pb"]["task"], []).append("|".join(str(c.get("md5")) for c in r["pb"].get("calls") or []))
net = re.compile(r"Connection|Timeout|timed out|APIError|APIStatus|InternalServer|ServiceUnavailable|RemoteDisconnected|RateLimit|refused|BadRequest|Maximum number of retries|50[0-9]")
ok |= {t for t, e in errs.items() if len(e) >= 3 and len(set(e[-3:])) == 1 and e[-1] and not net.search(e[-1])}
ok |= {t for t, e in errs.items() if len(e) >= 3 and all("Maximum number of retries" in x for x in e[-3:]) and pre[t][-1] and len(set(pre[t][-3:])) == 1}
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0
     and (int(sys.argv[3]) < 0 or int(t["fold"]) == int(sys.argv[3]))]
print(sum(t["id"] not in ok for t in T))
PY
}
window_ok() {  # ARMFILE WINDOW ARM SF
  $PY - $A/pb/$1 $2 $3 $4 <<'PY'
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
stats_line() {  # WINDOW, stats JSON in $WS_STATS
  $PY - $1 <<'PY'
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
run_job() {  # ID MODEL ARM SF ARMFILE WINDOW MODE
  local ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 WIN=$6 MODE=${7:-full} OUT=uni_$1 TF SP i pass rc lf chk st SRV
  if ! model_env $M; then say "$ID: model $M is not supported by this lane (Qwen only)"; touch $W/bad/$ID; return 0; fi
  if [ "$ARM" != base ]; then
    chk=$(window_ok $AF $WIN $ARM $SF)
    if [ "$chk" != ok ]; then say "$ID: $chk"; touch $W/bad/$ID; return 0; fi
  fi
  RUNPY=pb_run.py; SERVE=pb_serve_v4.py
  case $MODE in full) ;; step0) export PB_STEP0_ONLY=1 ;; fullkeep) RUNPY=$W/pb_run_keep.py ;; step0keep) export PB_STEP0_ONLY=1; RUNPY=$W/pb_run_keep.py ;;
    fullthink) SERVE=$W/pb_serve_think.py; export PB_MAXTOK=8192 ;; step0think) export PB_STEP0_ONLY=1 PB_MAXTOK=8192; SERVE=$W/pb_serve_think.py ;;
    fullthinkh) SERVE=$W/pb_serve_think_hist.py; export PB_MAXTOK=8192 ;; step0thinkh) export PB_STEP0_ONLY=1 PB_MAXTOK=8192; SERVE=$W/pb_serve_think_hist.py ;;
    *) say "$ID: mode $MODE unknown"; touch $W/bad/$ID; return 0 ;; esac
  if [ "$ARM" = base ]; then
    SRV="PB_ARM=base PB_SETFOLD=- PB_EDITPOS=prename"; TF=$SF
  else
    SRV="PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=prename PB_ARMFILE=$AF"
    [ "$WIN" = text ] && SRV="$SRV PB_PRENAME_MODE=precall"
    TF=$((1 - SF))
  fi
  for pass in 1 2 3; do
    { [ -e $W/STOP ] || [ -e $W/STOP_g$G ]; } && { say "STOP"; exit 0; }
    cd $A
    env $SRV PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=$MEM setsid $PY -u $SERVE >> $A/pb/logs/serve_$OUT.log 2>&1 < /dev/null &
    SP=$!
    echo $SP > $W/server_g$G.pid
    for i in $(seq 1 180); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 10; done
    if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
      say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $A/pb/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 60; continue
    fi
    say "$ID server up ($M $ARM s$SF window $WIN mode $MODE runner $RUNPY server $SERVE maxtok ${PB_MAXTOK:-2048}, pid $SP) $(grep -h 'hooks\|engine up' $A/pb/logs/serve_$OUT.log | tail -1 | cut -c1-140)"
    $PY -u $RUNPY --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --subset screen --workers $WK >> $A/pb/logs/run_$OUT.log 2>&1
    rc=$?
    st=$(curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats)
    echo "$st" >> $A/pb/logs/serve_$OUT.log
    export WS_STATS="$st"
    [ "$ARM" = base ] && say "$ID base stats: $(echo "$st" | cut -c1-300)" || say "$ID $(stats_line $WIN)"
    unset WS_STATS
    say "$ID think history: $(echo "$st" | $PY -c 'import json, sys
try:
    s = json.load(sys.stdin); print({k: v for k, v in s.items() if k.startswith("think")})
except Exception:
    print("no stats")')"
    kill $SP; wait $SP 2> /dev/null; sleep 10
    lf=$(pb_left $OUT $TF)
    say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2>/dev/null) left $lf"
    [ "$lf" = 0 ] && { touch $W/done/$ID; say "$ID done"; return 0; }
  done
  echo "$(date '+%F %T') g$G left $lf" >> $W/fail/$ID
  rmdir $W/claim/$ID 2> /dev/null
  say "$ID not finished after 3 passes (left $lf); claim released"
  return 1
}
say "lane v4 start pid $$"
echo $$ > $W/lane_g$G.pid
while true; do
  { [ -e $W/STOP ] || [ -e $W/STOP_g$G ]; } && { say "STOP"; exit 0; }
  if ! gpu_idle; then
    [ "$(cat $W/busy_g$G 2>/dev/null)" = 1 ] || say "GPU $G not idle (other process or memory in use); waiting"
    echo 1 > $W/busy_g$G; sleep 120; continue
  fi
  echo 0 > $W/busy_g$G
  job=""
  while read -r ID M ARM SF AF WIN MODE REST; do
    [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
    [ -e $W/done/$ID ] && continue; [ -e $W/bad/$ID ] && continue
    [ "$(cat $W/fail/$ID 2> /dev/null | wc -l)" -ge 3 ] && continue
    mkdir $W/claim/$ID 2> /dev/null || continue
    job="$ID $M $ARM $SF $AF $WIN ${MODE:-full}"; break
  done < <(cat $W/queue_ws_thinkh.txt 2> /dev/null)
  [ -z "$job" ] && { [ "$(cat $W/empty_g$G 2>/dev/null)" = 1 ] || say "queue empty"; echo 1 > $W/empty_g$G; sleep 300; continue; }
  echo 0 > $W/empty_g$G
  echo "$job" > $W/job_g$G
  say "claim $job"
  ( run_job $job ) || sleep 120
  echo idle > $W/job_g$G
done
