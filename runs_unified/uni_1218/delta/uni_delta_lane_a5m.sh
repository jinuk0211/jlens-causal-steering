#!/bin/bash
# Two slots per GPU on delta GPUs 1 and 2 (12-22 01:1x KST): slots G and Gs1, ports +G and +1G, queue_delta.txt. A job starts only if every process on the GPU is ours; an AD q4 job needs 11000 MiB free, any other job 23000. Copy of uni_delta_lane_a6n.sh. Earlier headers:
# Two slots per GPU on delta GPUs 0, 3, 4 (the user allowed them 12-21 21:5x KST): slots G and Gs1, ports +G and +1G. Jobs: queue_delta_a6box.txt (box randoms as whole arms). A process is ours if its command line or its working folder is under LJW/uni. PB memory share 0.42 of 48 GB = the box share of a 2080 Ti.
# Two-slot copy for delta GPU 5 (12-21 12:0x KST): slots 5 and 5s1, ports +5 and +15. A job starts only if every process on the GPU is ours and 23000 MiB are free.
# UNI delta lane, A6000 copy (2026-12-21 11:5x KST): delta GPU $1 (0 or 5; the user gave GPUs 0 and 5 at 12-21 11:4x). Jobs come from $S/queue_delta_a6.txt (whole random arms only, so no arm mixes GPU types); AD jobs run uni_delta_slice_a6.sh (AB_EXTRA_GPUS=0,5). Otherwise the same as uni_delta_lane.sh. Original header:
# UNI delta lane (2026-12-19 22:xx KST): delta GPU $1 (1 or 2 only; the user gave GPUs 1 and 2). Jobs come from $S/queue_delta.txt,
# which the PC loop fills with jobs it has already claimed on the vast box (claim dir there holds a 'delta' file). Line formats:
#   AD ID M ARM SX MODE SUITE TASKS(comma) ARMFILE      (as queue_x.txt on the box)
#   PB ID MODEL ARM SF ARMFILE EDITPOS LIMIT             (as queue_pb3.txt on the box)
#   AM ID M TAG ARM SEED_OFF NSEEDS                      (ab_ne.py amwin TAG in ab/r1203/ana, rows/batch 12 -> 8 -> 4 on OOM)
# Claim = mkdir $S/claim/ID, done = $S/done/ID (the loop copies results to the box and touches done there; a failed job releases its
# claim). A job starts only when the GPU has no compute process and >= 23000 MiB free (never share a GPU). Stop: touch $S/STOP or
# $S/STOP_g<G>.
# 12-20 09 KST: a PB task whose last 3 error rows end in the same non-network exception counts as finished (kept as an error row,
# as pf_full_report.py does), so a deterministic environment error no longer loops the lane.
# 12-20 22 KST: the same for "Maximum number of retries" when the last 3 tries stopped after the same non-empty call sequence (the server
# cannot serialize that model output, so every retry gets the same error).
# 12-20 14 KST: AM branch; a job that failed 3 times (lines in $S/fail/ID) is skipped; optional $2 = pid of an older lane of this GPU to
# wait for (its STOP_g<G> file is removed when it has exited).
N=$1; G=${N%%s*}; PO=$G; [ "$N" != "$G" ] && PO=$((G + 10)); S=/home/project-b/LJW/uni; LG=$S/logs/lane_delta_g$N.log
case $N in 1|1s1|2|2s1) ;; *) echo "delta lane a5m: slot must be 1, 1s1, 2 or 2s1"; exit 2 ;; esac
mkdir -p $S/claim $S/done $S/logs $S/lanestate $S/fail
echo $$ > $S/lanestate/delta_g$N.pid
say() { echo "$(date '+%F %T') delta g$N $*" >> $LG; }
gpu_idle() {
  local uuid p f
  uuid=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $G | tr -d ' ')
  for p in $(nvidia-smi --query-compute-apps=gpu_uuid,pid --format=csv,noheader | tr -d ' ' | grep "$uuid" | cut -d, -f2); do
    tr '\0' ' ' < /proc/$p/cmdline 2> /dev/null | grep -q "/home/project-b/LJW/uni/" || case "$(readlink /proc/$p/cwd 2> /dev/null)" in /home/project-b/LJW/uni/*) ;; *) return 1 ;; esac
  done
  f=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ')
  FREE=$f; [ "$f" -ge 11000 ]
}
pick() {
  local T ID REST
  while read -r T ID REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue
    [ "$(cat $S/fail/$ID 2> /dev/null | wc -l)" -ge 3 ] && continue
    case "$T $REST" in "AD q4 "*) ;; *) [ "$FREE" -ge 23000 ] || continue ;; esac
    mkdir $S/claim/$ID 2> /dev/null || continue
    echo "$T $ID $REST"; return 0
  done < $S/queue_delta.txt
  return 1
}
pb_env() {
  source /home/project-b/LJW/agentbench2/ops/env_ab.sh
  unset PB_PRENAME_MODE PB_LMONLY
  case $1 in
    q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216 PB_LMONLY=1; W=8; NS=8; MEM=0.90 ;;
    q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_LMONLY=1; W=4; NS=4; MEM=0.95 ;;
    g4) export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 PB_PRENAME_MODE=precall; W=10; NS=16; MEM=0.92 ;;
  esac
  export PB_DTYPE=float16 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
  export PB_A=$S/ab/ana PB_DIR=$S/ab/ana/pb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G
}
pb_left() {  # OUT FOLD LIMIT
  $PY - $S/ab/ana/pb/runs/$1.jsonl $S/ab/ana/pb/tasks.json $2 $3 <<'PY'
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
lim = int(sys.argv[4])
n_ok = sum(t["id"] in ok for t in T)
print(0 if lim > 0 and n_ok >= lim else sum(t["id"] not in ok for t in T) if lim == 0 else lim - n_ok)
PY
}
run_pb() {  # ID MODEL ARM SF ARMFILE EDITPOS LIMIT
  local ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 EP=$6 LIM=$7 OUT=uni_$1 TF=-1 SP i pass rc lf PORT=$((18600 + PO)) A=$S/ab/ana
  ( pb_env $M
    PY=/home/project-b/LJW/ontoloop/.venv/bin/python
    local SRV="PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=$EP PB_ARMFILE=$AF"
    [ "$ARM" = base ] && SRV="PB_ARM=base PB_SETFOLD=- PB_EDITPOS=$EP" || TF=$((1 - SF))
    mkdir -p $A/pb/runs $A/pb/logs
    for pass in 1 2 3; do
      [ -e $S/STOP ] && exit 9
      cd $A
      env $SRV PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=$MEM setsid $PY -u pb_serve_v4.py >> $A/pb/logs/serve_$OUT.log 2>&1 < /dev/null &
      SP=$!
      for i in $(seq 1 180); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 10; done
      if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
        say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $A/pb/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 60; continue
      fi
      say "$ID server up ($M $ARM s$SF $EP lim $LIM, pid $SP)"
      FARG=""; [ $TF -ge 0 ] && FARG="--fold $TF"; LARG=""; [ "$LIM" != 0 ] && LARG="--limit $LIM"
      $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 $FARG $LARG --subset screen --workers $W >> $A/pb/logs/run_$OUT.log 2>&1
      rc=$?
      curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $A/pb/logs/serve_$OUT.log; echo >> $A/pb/logs/serve_$OUT.log
      kill $SP; wait $SP 2> /dev/null; sleep 10
      lf=$(pb_left $OUT $TF $LIM)
      say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2>/dev/null) left $lf"
      [ "$lf" = 0 ] && exit 0
    done
    exit 1 )
}
run_am() {  # ID M TAG ARM OFF NS
  local ID=$1 M=$2 TAG=$3 ARM=$4 OFF=$5 NS=$6 RB AMA=$S/ab/r1203/ana
  ( source /home/project-b/LJW/agentbench2/ops/env_ab.sh
    unset AB_NL AB_DTYPE
    export AB_ALLOW_SHARED=1 TRANSFORMERS_OFFLINE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080
    case $M in
      q4) export AB_MODEL=Qwen/Qwen3.5-4B AB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a AB_NN=9216 AB_NE=$AMA/neq4 ;;
      q9) export AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288 AB_NE=$AMA/neq9 ;;
      g4) export AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42 AB_NE=$AMA/neg4 ;;
      *) exit 2 ;;
    esac
    export AB_ARMS=$ARM AB_SEED_OFF=$OFF AB_SEEDS=$NS AB_ROWS_SUFFIX=_${ARM}_s$OFF
    cd $AMA
    for RB in 12 8 4; do
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      say "$ID amwin rows/batch $RB"
      AB_STEER_ROWS=$RB /home/project-b/LJW/ontoloop/.venv/bin/python -u ab_ne.py amwin $TAG >> $S/logs/am_${ID}.log 2>&1
      [ -f $AB_NE/steer_am/${TAG}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      tail -60 $S/logs/am_${ID}.log | grep -qi "out of memory" || exit 3
    done
    exit 4 )
}
say "delta lane start pid $$"
if [ -n "${2:-}" ]; then
  say "waiting for the older lane pid $2"
  while kill -0 $2 2> /dev/null; do sleep 15; done
  rm -f $S/STOP_g$N
  say "older lane pid $2 has exited; taking over"
fi
while true; do
  { [ -e $S/STOP ] || [ -e $S/STOP_g$N ]; } && { say "STOP"; exit 0; }
  if ! gpu_idle; then
    [ "$(cat $S/lanestate/delta_g$N.busy 2>/dev/null)" = 1 ] || say "GPU $G not idle (other process or memory in use); waiting"
    echo 1 > $S/lanestate/delta_g$N.busy; sleep 120; continue
  fi
  echo 0 > $S/lanestate/delta_g$N.busy
  line=$(pick) || { echo idle > $S/lanestate/delta_g$N.job; sleep 300; continue; }
  set -- $line; T=$1; ID=$2
  echo "$ID" > $S/lanestate/delta_g$N.job
  say "claim $line"
  if [ "$T" = AD ]; then
    shift; ID=$1 M=$2 ARM=$3 SX=$4 MODE=$5 SUITE=$6 TASKS=$7 AF=$8
    AB_ARMFILE=$AF bash $S/uni_delta_slice_a5m.sh $M $ARM $((18500 + PO)) $G $MODE $SUITE $SX "$(echo $TASKS | tr ',' ' ')" >> $LG 2>&1
    rc=$?
  elif [ "$T" = PB ]; then
    shift; run_pb "$@"; rc=$?
  elif [ "$T" = AM ]; then
    shift; run_am "$@"; rc=$?
  else
    say "unknown job type $T"; rc=2
  fi
  say "$ID rc=$rc"
  echo idle > $S/lanestate/delta_g$N.job
  [ $rc = 0 ] && touch $S/done/$ID || { echo "$(date '+%F %T') g$G rc=$rc" >> $S/fail/$ID; rmdir $S/claim/$ID 2> /dev/null; sleep 120; }
done
