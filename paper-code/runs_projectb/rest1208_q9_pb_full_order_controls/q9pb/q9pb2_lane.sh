#!/bin/bash
# rest1208 18:2x: 9B PB edited arms on project-b A6000 GPUs 3-5 (user 18:2x): H1024 and rH1024 (seed 72) of the fold-1 tasks in to_pb2_s0.txt (set fold 0)
# and of the fold-0 tasks in to_pb2_s1.txt (set fold 1), moved from 13319 (claimed there); H and rH of a task on the same GPU type.
# PB_ONLY/PB_CLAIM), arms (md5 6831cd5a, 9d54f8c1), harness (propensity-evaluation 09872f3), scen (same md5), vLLM 0.34.0 / torch 2.14.0+cu130 /
# transformers 5.22.2, bf16, LM only, W 6. Tasks shared by the two GPUs via claims q9pb/claim/<phase>/<task>. Output q9pb/ana/pb/runs/
# q9pb_<arm>_s<SF>_g<G>.jsonl. usage: bash q9pb_lane.sh GPU. Stop: touch rest1208/q9pb/STOP.
G=$1; PORT=$((18460 + G)); W=${Q9_W:-12}; MEM=0.9
B=/home/project-b/LJW/agentbench2; S=$B/rest1208/q9pb; A=$S/ana; LG=$S/lane_q9pb2.log; PY=/home/project-b/LJW/ontoloop/.venv/bin/python
source $B/ops/env_ab.sh
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PB_A=$A PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_DTYPE=bfloat16 PB_LMONLY=1
export CUDA_VISIBLE_DEVICES=$G
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
FORB=$(for x in 0 1 2 3 4 5; do [ $x != $G ] && echo $x; done | paste -sd,)
exec 9> $B/ana/cn/locks/gpu$G.lock
flock -w 3600 9 || { say "gpu$G lock not free after 1 h"; exit 3; }
AB_FORBIDDEN_GPUS=$FORB bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }
mkdir -p $S/claim2/H_s0 $S/claim2/rH_s0 $S/claim2/H_s1 $S/claim2/rH_s1 $A/pb/runs $A/pb/logs $S/logs
unclaimed() { local n=0; for t in $(cat $S/to_pb2_${1#*_}.txt); do [ -d $S/claim2/$1/$t ] || n=$((n + 1)); done; echo $n; }
release_errors() {
  $PY - $A/pb/runs/$1.jsonl $S/claim2/$2 $A/pb/runs <<'PY'
import json, sys, os, glob
out, cdir, rdir = sys.argv[1:4]
arm = os.path.basename(out).split("_")[1]
ok = set()
for f in glob.glob(os.path.join(rdir, f"q9pb_{arm}_*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
bad = set()
if os.path.exists(out):
    for l in open(out, encoding="utf-8"):
        r = json.loads(l)
        if "error" in r and r["pb"]["task"] not in ok:
            bad.add(r["pb"]["task"])
for t in bad:
    try:
        os.rmdir(os.path.join(cdir, t))
    except OSError:
        pass
print(len(bad))
PY
}
phase() {
  local PH=$1 ARM=$2 AF=$3 EP=$4 SF=$5 FOLD=$6
  local TAG=q9pb_${ARM}_s${SF}_g$G FO=""
  [ "$FOLD" != all ] && FO="--fold $FOLD"
  for pass in 1 2 3; do
    [ -f $S/STOP2 ] && { say STOP2; exit 0; }
    [ "$(unclaimed $PH)" = 0 ] && return 0
    cd $A
    PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=$AF PB_SETFOLD=$SF PB_EDITPOS=$EP PB_TAG=$TAG PB_MEM=$MEM PB_NSEQ=$W \
      $PY -u pb_serve_v4.py >> $S/logs/serve_$TAG.log 2>&1 &
    local SP=$!
    for i in $(seq 1 120); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
      kill -0 $SP 2> /dev/null || { say "server died before ready: $TAG"; return 4; }
      sleep 10
    done
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null || { say "server not ready after 20 min: $TAG"; kill $SP; return 4; }
    say "server up $TAG ($PH pass $pass, unclaimed $(unclaimed $PH)) $(grep -h -o 'GPU KV cache size: [0-9,]* tokens' $S/logs/serve_$TAG.log | tail -1) $(grep -h 'hooks:' $S/logs/serve_$TAG.log | tail -1 | cut -c1-110)"
    PB_CLAIM=$S/claim2/$PH PB_ONLY=$S/to_pb2_${PH#*_}.txt $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $TAG --arm $ARM --lane a6000 \
      --subset screen $FO --workers $W >> $S/logs/run_$TAG.log 2>&1
    local rc=$?
    curl -s http://127.0.0.1:$PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
    kill $SP; wait $SP 2> /dev/null
    local nb=$(release_errors $TAG $PH)
    say "$TAG pass $pass rc=$rc, released error tasks: $nb"
    [ "$nb" = 0 ] && return 0
  done
}
say "lane start pid $$ W=$W MEM=$MEM"
phase H_s0 H1024 arms_s0nm64.json prename 0 1 || exit 4
phase rH_s0 rH1024 arms_s0nm64r72.json prename 0 1 || exit 4
phase H_s1 H1024 arms_s0nm64.json prename 1 0 || exit 4
phase rH_s1 rH1024 arms_s0nm64r72.json prename 1 0 || exit 4
say "lane exit (q9pb2 phases done or claimed)"
