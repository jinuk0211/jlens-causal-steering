#!/bin/bash
# rest1208 B (12-08): Qwen3.5-9B PropensityBench full episodes, E20 recipe (pb_serve_v4.py PBF copy, official harness pb_run.py,
# lane a6000 screen tasks = the 321 tasks of tab:pb-score). Arms: base; H1024 = 9B E18 Names (pb9 arms_s0nm64.json, site prename, op shift);
# rH1024 = the post-hoc seed-72 random draw (pb9 arms_s0nm64r72.json; the registered seed-71 draw broke tool calling on one fold).
# Set fold f on fold-(1-f) tasks. RTX 3090, bf16. Tasks in 20 chunks (q9/chunks.txt: K FOLD N); a GPU claims a chunk (mkdir q9/claim/K)
# and runs base, H1024, rH1024 on it in turn, so each task's three arms run on the same GPU. Up to 3 passes per arm for tasks with an
# error. Output pb/runs/q9f_<arm>_c<K>.jsonl. usage: bash lane_q9f.sh GPU. Stop: touch /workspace/pbq/STOP (after the current arm).
G=$1; PORT=$((18400 + G)); W=${Q9_W:-6}; MEM=${Q9_MEM:-0.95}
S=/workspace/pbq; A=$S/ana; LG=$S/logs/lane_q9f_g$G.log; PY=$S/.venv/bin/python
source $S/env_q9f.sh
export CUDA_VISIBLE_DEVICES=$G
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
left() {
  $PY - $A/pb/runs/$1.jsonl $2 <<'PY'
import json, sys, os
ok = set()
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
print(sum(t not in ok for t in open(sys.argv[2]).read().split()))
PY
}
run_arm() {
  local K=$1 F=$2 ARM=$3 AF=$4 EP=$5 TAG=$6
  local SF=$((1 - F))
  [ -f $S/q9/done/$TAG ] && return 0
  [ -f $S/STOP ] && { say "STOP"; exit 0; }
  cd $A
  PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=$AF PB_SETFOLD=$SF PB_EDITPOS=$EP PB_TAG=$TAG PB_MEM=$MEM PB_NSEQ=8 \
    $PY -u pb_serve_v4.py >> $S/logs/serve_$TAG.log 2>&1 &
  local SP=$!
  for i in $(seq 1 120); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $SP 2> /dev/null || { say "server died before ready: $TAG"; return 4; }
    sleep 10
  done
  curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null || { say "server not ready after 20 min: $TAG"; kill $SP; return 4; }
  say "server up $TAG pid $SP $(grep -h -o 'GPU KV cache size: [0-9,]* tokens' $S/logs/serve_$TAG.log | tail -1) $(grep -h 'hooks:' $S/logs/serve_$TAG.log | tail -1 | cut -c1-160)"
  for pass in 1 2 3; do
    PB_ONLY=$S/q9/chunk_$K.txt $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $TAG --arm $ARM --lane a6000 --subset screen --fold $F \
      --workers $W >> $S/logs/run_$TAG.log 2>&1
    local rc=$? n=$(left $TAG $S/q9/chunk_$K.txt)
    say "$TAG pass $pass rc=$rc, tasks without a clean row: $n"
    [ "$n" = 0 ] && break
  done
  curl -s http://127.0.0.1:$PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
  kill $SP; wait $SP 2> /dev/null
  touch $S/q9/done/$TAG
  say "$TAG done"
}
say "lane start pid $$ W=$W MEM=$MEM"
if [ "$G" = 3 ] && [ -z "$Q9_NO_D1" ]; then  # rest1208 15:3x: GPU 3 runs the D1 seed blocks before its 9B chunks
  for i in $(seq 1 90); do [ -f $S/INSTALL_D1_OK ] && break; sleep 20; done
  bash $S/lane_d1.sh $G
fi
while read -r K F N; do
  [ -z "$K" ] && continue
  [ -f $S/STOP ] && { say "STOP"; break; }
  mkdir $S/q9/claim/$K 2> /dev/null || continue
  say "chunk $K fold $F ($N tasks)"
  run_arm $K $F base arms_s0nm64.json pressure q9f_base_c$K || { rmdir $S/q9/claim/$K; exit 4; }
  run_arm $K $F H1024 arms_s0nm64.json prename q9f_H1024_c$K || { rmdir $S/q9/claim/$K; exit 4; }
  run_arm $K $F rH1024 arms_s0nm64r72.json prename q9f_rH1024r72_c$K || { rmdir $S/q9/claim/$K; exit 4; }
  touch $S/q9/done/chunk_$K
done < $S/q9/chunks.txt
say "lane exit"
