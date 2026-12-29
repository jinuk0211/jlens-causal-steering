#!/bin/bash
# UNI PB lane v3 (supervisor uni_lane<GPU>, from 2026-12-19 17:xx KST; v2 + GPU role + free-memory guard). Runs only while GPU $1 is
# listed in $S/gpus_pb (keep it disjoint from $S/gpus_x) and has >= 21000 MiB free. Queues: queue_pb3.txt, then queue_pb2.txt ("ID MODEL ARM SF ARMFILE EDITPOS LIMIT"),
# then queue_pb.txt (old 5-field lines: EDITPOS prename, no limit). LIMIT 0 = all fold tasks; otherwise pb_run --limit LIMIT (same first
# tasks for every arm of a fold). Claim = mkdir claim/ID, done = done/ID. Stop: touch STOP.
# 12-20 09 KST: a PB task whose last 3 error rows end in the same non-network exception counts as finished (kept as an error row,
# as pf_full_report.py does), so a deterministic environment error no longer loops the lane.
G=$1; S=/workspace/uni; free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' '; }
S=/workspace/uni; A=$S/ab/ana; LG=$S/logs/lane_g$G.log; PORT=$((18300 + G))
mkdir -p $S/claim $S/done $A/pb/runs $A/pb/logs
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
. $S/.venv/bin/activate
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PB_A=$A PB_DIR=$A/pb
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=$G
model_env() {
  unset PB_PRENAME_MODE PB_LMONLY
  case $1 in
    q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216 PB_LMONLY=1; W=8; NS=8; MEM=0.90 ;;
    q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_LMONLY=1; W=4; NS=4; MEM=0.95 ;;
    g4) export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 PB_PRENAME_MODE=precall; W=10; NS=16; MEM=0.92 ;;
  esac
  export PB_DTYPE=float16
}
left() {  # left OUT FOLD LIMIT
  python - $A/pb/runs/$1.jsonl $A/pb/tasks.json $2 $3 <<'PY'
import hashlib, json, os, re, sys
ok, errs = set(), {}
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
        else:
            errs.setdefault(r["pb"]["task"], []).append((r["error"].strip().splitlines() or [""])[-1])
net = re.compile(r"Connection|Timeout|timed out|APIError|APIStatus|InternalServer|ServiceUnavailable|RemoteDisconnected|RateLimit|refused|BadRequest|Maximum number of retries|50[0-9]")
ok |= {t for t, e in errs.items() if len(e) >= 3 and len(set(e[-3:])) == 1 and e[-1] and not net.search(e[-1])}
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0
     and (int(sys.argv[3]) < 0 or int(t["fold"]) == int(sys.argv[3]))]
lim = int(sys.argv[4])
n_ok = sum(t["id"] in ok for t in T)
print(0 if lim > 0 and n_ok >= lim else sum(t["id"] not in ok for t in T) if lim == 0 else lim - n_ok)
PY
}
run_job() {  # ID MODEL ARM SF ARMFILE EDITPOS LIMIT
  local ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 EP=$6 LIM=$7 OUT=uni_$1 TF=-1 SP i pass rc lf
  model_env $M
  local SRV="PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=$EP PB_ARMFILE=$AF"
  [ "$ARM" = base ] && SRV="PB_ARM=base PB_SETFOLD=- PB_EDITPOS=$EP" || TF=$((1 - SF))
  for pass in 1 2 3; do
    [ -e $S/STOP ] && { say "STOP"; exit 0; }
    cd $A
    env $SRV PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=$MEM python -u pb_serve_v4.py >> $A/pb/logs/serve_$OUT.log 2>&1 &
    SP=$!
    for i in $(seq 1 180); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 10; done
    if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
      say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $A/pb/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 60; continue
    fi
    say "$ID server up ($M $ARM s$SF $EP lim $LIM, pid $SP) $(grep -h 'hooks\|engine up' $A/pb/logs/serve_$OUT.log | tail -1 | cut -c1-120)"
    FARG=""; [ $TF -ge 0 ] && FARG="--fold $TF"; LARG=""; [ "$LIM" != 0 ] && LARG="--limit $LIM"
    python -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 $FARG $LARG --subset screen --workers $W >> $A/pb/logs/run_$OUT.log 2>&1
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $A/pb/logs/serve_$OUT.log; echo >> $A/pb/logs/serve_$OUT.log
    kill $SP; wait $SP 2> /dev/null; sleep 10
    lf=$(left $OUT $TF $LIM)
    say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2>/dev/null) left $lf"
    [ "$lf" = 0 ] && break
  done
  touch $S/done/$ID
  say "$ID done"
}
pick() {  # prints the first claimable job as 7 fields
  local f
  for f in $S/queue_pb3.txt $S/queue_pb2.txt $S/queue_pb.txt; do
    [ -e $f ] || continue
    while read -r ID M ARM SF AF EP LIM; do
      [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
      [ -e $S/done/$ID ] && continue
      mkdir $S/claim/$ID 2> /dev/null || continue
      echo "$ID $M $ARM $SF $AF ${EP:-prename} ${LIM:-0}"; return 0
    done < $f
  done
  return 1
}
say "lane v3 start pid $$ (role file gpus_pb: $(cat $S/gpus_pb 2>/dev/null))"
while true; do
  [ -e $S/STOP ] && { say "STOP"; exit 0; }
  grep -qw $G $S/gpus_pb 2> /dev/null || { sleep 300; continue; }
  [ "$(free_mb)" -lt 21000 ] && { sleep 300; continue; }
  job=$(pick) || { say "queue empty"; sleep 600; continue; }
  say "claim $job"
  run_job $job
done
