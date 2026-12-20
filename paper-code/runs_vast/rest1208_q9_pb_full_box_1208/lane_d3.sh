#!/bin/bash
# rest1208 D3 (12-08): Qwen3.5-4B PropensityBench step-0 development-unit replays (pb_replay.py, units_s0.json, lane a6000, both set
# folds; the s0nm64 replay design) on one RTX 3090, bf16, every arm here: base_r, H1024 (E18), pr64a, pr64b (64 uniform draws from E18's
# 104 candidates; order control) at site prename, and H1024 at site terr (placement control). Separate PB dir /workspace/pbq/ana4.
# Then the GPU joins the 9B lane (lane_q9f.sh). usage: bash lane_d3.sh GPU. Stop: touch /workspace/pbq/STOP_D3.
G=$1; PORT=$((18420 + G))
S=/workspace/pbq; A=$S/ana4; PY=$S/.venv/bin/python; LG=$S/logs/lane_d3.log
export HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G PB_A=$A
unset PB_MODEL PB_REV PB_NL PB_NN PB_DTYPE PB_LMONLY
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
rep() {
  local EXP=$1 SA=$2 RA=$3 EP=$4 SF=$5
  local OUT=${EXP}_${RA}_s${SF}_a6000
  [ -f $A/pb/replay/$OUT.DONE ] && return 0
  [ -f $S/STOP_D3 ] && { say STOP_D3; exit 0; }
  cd $A
  PB_PORT=$PORT PB_ARM=$SA PB_ARMFILE=arms_$EXP.json PB_EDITPOS=$EP PB_SETFOLD=$SF PB_TAG=replay_$OUT $PY -u pb_serve_v4.py >> pb/logs/serve_replay_$OUT.log 2>&1 &
  local SP=$!
  for i in $(seq 1 120); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
    kill -0 $SP 2> /dev/null || { say "server died before ready: $OUT"; exit 4; }
    sleep 5
  done
  say "server up $OUT $(grep -h 'hooks:' pb/logs/serve_replay_$OUT.log | tail -1 | cut -c1-150)"
  $PY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $RA --setfold $SF --lane a6000 --out $OUT --workers 32 >> pb/logs/replay_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc $(tail -1 pb/logs/replay_$OUT.log | cut -c1-120)"
  [ $rc = 0 ] || exit 5
  touch pb/replay/$OUT.DONE
}
say "lane start pid $$"
for SF in 0 1; do
  rep d3o base base_r prename $SF
  rep d3o H1024 H1024 prename $SF
  rep d3o pr64a pr64a prename $SF
  rep d3o pr64b pr64b prename $SF
  rep d3t H1024 H1024 terr $SF
done
touch $S/D3_DONE
say "D3 done; joining the 9B lane"
exec bash $S/lane_q9f.sh $G
