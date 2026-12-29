#!/bin/bash
# UNI PB lane (supervisor program uni_lane<GPU>): takes jobs from $S/queue_pb.txt ("ID MODEL ARM SF ARMFILE"), one at a time on GPU $1.
# Claim = mkdir $S/claim/ID; done = $S/done/ID. Resumable: pb_run.py skips tasks that already have a clean row; up to 3 passes.
# ARM base runs all 321 screen tasks (lane a6000); other arms use set fold SF on fold 1-SF tasks. Stop: touch $S/STOP.
G=$1; S=/workspace/uni; A=$S/ab/ana; LG=$S/logs/lane_g$G.log; PORT=$((18300 + G))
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
left() {  # left OUT FOLD(-1 = both): screen a6000 tasks without a clean row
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
run_job() {  # ID MODEL ARM SF ARMFILE
  local ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 OUT=uni_$1 TF=-1 SP i pass rc lf
  model_env $M
  local SRV="PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=prename PB_ARMFILE=$AF"
  [ "$ARM" = base ] && SRV="PB_ARM=base PB_SETFOLD=- PB_EDITPOS=prename" || TF=$((1 - SF))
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
    say "$ID server up ($M $ARM s$SF, pid $SP) $(grep -h 'hooks\|engine up' $A/pb/logs/serve_$OUT.log | tail -1 | cut -c1-140)"
    if [ $TF -ge 0 ]; then FARG="--fold $TF"; else FARG=""; fi
    python -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 $FARG --subset screen --workers $W >> $A/pb/logs/run_$OUT.log 2>&1
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $A/pb/logs/serve_$OUT.log; echo >> $A/pb/logs/serve_$OUT.log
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
  while read -r ID M ARM SF AF; do
    [ -z "$ID" ] && continue; [ "${ID:0:1}" = "#" ] && continue
    [ -e $S/done/$ID ] && continue
    mkdir $S/claim/$ID 2> /dev/null || continue
    job="$ID $M $ARM $SF $AF"; break
  done < $S/queue_pb.txt
  [ -z "$job" ] && { say "queue empty"; sleep 600; continue; }
  say "claim $job"
  run_job $job
done
