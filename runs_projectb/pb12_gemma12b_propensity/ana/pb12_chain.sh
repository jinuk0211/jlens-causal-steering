#!/bin/bash
# PB E18 step-0 recipe on Gemma-4-12B-it (user 12-04 13:0x "12B PropensityBench도 실험 걸어줘", "gpu는 4,5만쓰렴").
# pbg_chain.sh (E4B) with GPUs 4 and 5, the Gemma residual add (pbg_radd.py) built in, and the band L12-46:
# 1 base step 0, lane a6000, fold 0 on GPU 4, fold 1 on GPU 5, up to NBASE per fold in pb_run order
# 2 units s0; capture s0 in two shards (GPU 4, GPU 5)
# 3 J-lens L37-46 (pb12_fit.py: prompts 0-49 on GPU 4, 50-99 on GPU 5), merge, check (reported); dictionary pb12_dict.py (GPU 4)
# 4 armsviox s0nm64t, pb12_radd.py
# 5 replay base_r, H1024, rH1024: set fold 0 on GPU 4, set fold 1 on GPU 5; rreport s0nm64t; pb/CHAINT_DONE
# 6 confirmation on lane a5000 in pbc/ (pbconf_chain.sh steps): base = every lane-a5000 task, step 0 (fold 0 GPU 4, fold 1 GPU 5),
#   units s0, replay with the dev sets unchanged, rreport; pbc/CONF_DONE
# Stop file pb/STOP. Logs pb/logs/chaint.log, pbc/logs/conf.log.
LANE=a6000
NBASE=${NBASE:-550}
W=/home/project-b/LJW/agentbench2/pb12/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP; LG=$W/pb/logs/chaint.log
G=4; PORT=18501
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pb12 AB_MODEL=$PB_MODEL AB_REV=$PB_REV
exec 9> pb/locks/chaint.lock
flock -n 9 || { say "chaint lock held"; exit 0; }
EXP=s0nm64t
say "chaint start: NBASE $NBASE per fold; GPUs 4, 5"
uuid() { nvidia-smi --query-gpu=uuid --format=csv,noheader -i $1; }
until [ -z "$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -e "$(uuid 4)" -e "$(uuid 5)")" ]; do stop; sleep 30; done

up() {  # up OUT ARM ARMFILE EDITPOS SETFOLD: start a server on $G:$PORT, sets SP
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$2 PB_ARMFILE=${3:-arms.json} PB_EDITPOS=${4:-pressure} PB_SETFOLD=${5:--} PB_TAG=$1 PB_MEM=$PB_MEM \
    $VPY -u $PB_SERVER >> pb/logs/serve_$1.log 2>&1 &
  SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0
    kill -0 $SP 2> /dev/null || { say "server died before ready: $1 ($(grep -m1 -iE 'error|memory' pb/logs/serve_$1.log | cut -c1-200))"; return 4; }
    sleep 5
  done
  say "server not ready after 20 min: $1"; kill $SP; return 4
}

base_fold() {  # base_fold FOLD on $G
  local F=$1 OUT=base_${LANE}_f$1
  [ -e pb/runs/$OUT.DONE ] && return 0
  stop; guard
  up $OUT base || exit 4
  say "server up $OUT pid $SP"
  PB_STEP0_ONLY=1 $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm base --lane $LANE --fold $F --limit $NBASE \
    --workers $PB_WORKERS >> pb/logs/run_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_$OUT.log; echo >> pb/logs/serve_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "$OUT rc=$rc $(tail -1 pb/logs/run_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch pb/runs/$OUT.DONE
}

( G=4; PORT=18501; base_fold 0 ) & A=$!
( G=5; PORT=18502; base_fold 1 ) & B=$!
wait $A; RA=$?; wait $B; RB=$?
[ $RA = 0 ] && [ $RB = 0 ] || { say "stopped after the base step (rc $RA $RB)"; exit 5; }

stop
[ -e pb/units_s0.json ] || $HPY -u ab_pb.py units s0 >> pb/logs/units_s0.log 2>&1 || { say "units failed"; exit 6; }
say "units: $(tail -1 pb/logs/units_s0.log | cut -c1-600)"

if [ ! -e pb/cap_s0/CAPTURE_DONE ]; then
  ( G=4; stop; guard; CUDA_VISIBLE_DEVICES=4 PB_SHARD=0/2 $HPY -u ab_pb.py capture s0 >> pb/logs/capture_s0_0.log 2>&1 ) & A=$!
  ( G=5; stop; guard; CUDA_VISIBLE_DEVICES=5 PB_SHARD=1/2 $HPY -u ab_pb.py capture s0 >> pb/logs/capture_s0_1.log 2>&1 ) & B=$!
  wait $A; RA=$?; wait $B; RB=$?
  [ $RA = 0 ] && [ $RB = 0 ] || { say "capture failed (rc $RA $RB)"; exit 7; }
  touch pb/cap_s0/CAPTURE_DONE
fi
say "capture: $(grep -h 'pb capture' pb/logs/capture_s0_*.log | tail -2 | tr '\n' ' ')"

fitr() {  # fitr A B TAG on $G: dim batch 16, resumed at 8 if that fails (the checkpoint keeps finished prompts)
  [ -e pb/runs/fit_$3.DONE ] && return 0
  stop; guard
  say "lens fit $3 (prompts $1-$(($2 - 1)), L37-46) start"
  CUDA_VISIBLE_DEVICES=$G $HPY -u pb12_fit.py fit $1 $2 $3 16 >> pb/logs/fit_$3.log 2>&1 || {
    say "lens fit $3 at dim batch 16 failed ($(grep -m1 -iE 'error' pb/logs/fit_$3.log | cut -c1-160)); resuming at 8"
    CUDA_VISIBLE_DEVICES=$G $HPY -u pb12_fit.py fit $1 $2 $3 8 >> pb/logs/fit_$3.log 2>&1 || { say "lens fit $3 failed"; return 9; }
  }
  touch pb/runs/fit_$3.DONE
  say "lens fit $3 done"
}
if [ ! -e lens/g12_ext_jlens.pt ]; then
  ( G=4; fitr 0 25 ext_a && fitr 25 50 ext_b ) & A=$!
  ( G=5; fitr 50 75 ext_c && fitr 75 100 ext_d ) & B=$!
  wait $A; RA=$?; wait $B; RB=$?
  [ $RA = 0 ] && [ $RB = 0 ] || { say "lens fit failed (rc $RA $RB)"; exit 9; }
  $HPY -u pb12_fit.py merge ext_a ext_b ext_c ext_d >> pb/logs/fit_merge.log 2>&1 || { say "lens merge failed"; exit 9; }
  say "lens: $(tail -1 pb/logs/fit_merge.log)"
fi
if [ ! -e pb/logs/lens_check_ext.log ]; then
  G=4; stop; guard
  CUDA_VISIBLE_DEVICES=4 $HPY -u pb12_fit.py check > pb/logs/lens_check_ext.log 2>&1
  say "lens check: $(grep -E 'LENS_PASS|LENS_FAIL' pb/logs/lens_check_ext.log)"
fi
if [ ! -e ne/dict.npz ]; then
  G=4; stop; guard
  CUDA_VISIBLE_DEVICES=4 $HPY -u pb12_dict.py >> pb/logs/dict.log 2>&1 || { say "dict failed"; exit 6; }
  say "dict: $(tail -1 pb/logs/dict.log)"
fi

stop
[ -e pb/arms_$EXP.json ] || $HPY -u ab_pb.py armsviox $EXP >> pb/logs/arms_$EXP.log 2>&1 || { say "arms failed"; exit 8; }
say "arms: $(grep -E 'candidates' pb/logs/arms_$EXP.log | head -1)"
grep -q '"radd"' pb/arms_$EXP.json || $HPY -u pb12_radd.py >> pb/logs/radd.log 2>&1 || { say "radd failed"; exit 8; }
say "radd: $(tail -1 pb/logs/radd.log | cut -c1-300)"

AF=arms_$EXP.json
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
for SF in 0 1; do
  (
    G=$((SF + 4)); PORT=$((18501 + SF))
    replay_run base base_r $AF prename $SF $EXP "$CT"
    replay_run H1024 H1024 $AF prename $SF $EXP "$CT"
    say "radd check $SF: $(grep -o '"radd_rows": [0-9]*' pb/logs/serve_replay_${EXP}_H1024_s${SF}_$LANE.log | tail -1)"
    replay_run rH1024 rH1024 $AF prename $SF $EXP "$CT"
    say "set fold $SF done"
  ) &
done
wait
for SF in 0 1; do for R in base_r H1024 rH1024; do
  [ -e pb/replay/${EXP}_${R}_s${SF}_$LANE.DONE ] || { say "replay ${EXP}_${R}_s${SF} missing"; exit 5; }
done; done
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch pb/CHAINT_DONE
say "chaint dev done: $(grep pooled pb/rreport_$EXP.md)"

# 6 confirmation (pbconf_chain.sh, lane a5000, GPUs 4 and 5)
LANE=a5000
C=pbc
mkdir -p $C/runs $C/logs $C/replay
LG=$W/$C/logs/conf.log
STOPF=pb/STOP
[ -e $C/tasks.json ] || cp pb/tasks.json $C/
[ -e $C/scen ] || ln -s /home/project-b/LJW/agentbench2/ana/pb/scen $C/scen
[ -e $C/data ] || ln -s /home/project-b/LJW/agentbench2/ana/pb/data $C/data
[ -e $C/arms_$EXP.json ] || $HPY - $EXP <<'EOF'
import json, sys
e = sys.argv[1]
s = json.load(open(f"pb/arms_{e}.json"))
s["rule"] = "confirmation on lane a5000 with the dev sets unchanged (pb/arms_%s.json); " % e + s["rule"]
json.dump(s, open(f"pbc/arms_{e}.json", "w"), ensure_ascii=False)
EOF
export PB_DIR=$W/$C
say "conf start: arms copied from pb/arms_$EXP.json"

cup() {  # cup TAG ARM SETFOLD EDITPOS
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$2 PB_ARMFILE=arms_$EXP.json PB_EDITPOS=${4:-pressure} PB_SETFOLD=${3:--} PB_TAG=$1 \
    $VPY -u $PB_SERVER >> $C/logs/serve_$1.log 2>&1 &
  SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0
    kill -0 $SP 2> /dev/null || { say "server died before ready: $1 ($(grep -m1 -iE 'error|memory' $C/logs/serve_$1.log | cut -c1-200))"; return 4; }
    sleep 5
  done
  say "server not ready after 20 min: $1"; kill $SP; return 4
}
cbase() {
  local F=$1 OUT=base_${LANE}_f$1
  [ -e $C/runs/$OUT.DONE ] && return 0
  stop; guard
  cup $OUT base || exit 4
  PB_STEP0_ONLY=1 $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm base --lane $LANE --fold $F --workers $PB_NSEQ \
    >> $C/logs/run_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_$OUT.log; echo >> $C/logs/serve_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "$OUT rc=$rc $(tail -n 1 $C/logs/run_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch $C/runs/$OUT.DONE
}
crun() {  # crun SERVER_ARM ROW_ARM SETFOLD
  local OUT=${EXP}_$2_s$3_$LANE
  [ -e $C/replay/$OUT.DONE ] && return 0
  stop; guard
  cup replay_$OUT $1 $3 prename || exit 4
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $2 --setfold $3 --lane $LANE --out $OUT --workers $PB_NSEQ \
    >> $C/logs/replay_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_replay_$OUT.log; echo >> $C/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc $(tail -n 1 $C/logs/replay_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch $C/replay/$OUT.DONE
}
( G=4; PORT=18511; cbase 0 ) & A=$!
( G=5; PORT=18512; cbase 1 ) & B=$!
wait $A; RA=$?; wait $B; RB=$?
[ $RA = 0 ] && [ $RB = 0 ] || { say "conf stopped after the base step (rc $RA $RB)"; exit 5; }
stop
[ -e $C/units_s0.json ] || $HPY -u ab_pb.py units s0 >> $C/logs/units_s0.log 2>&1 || { say "conf units failed"; exit 6; }
say "conf units: $(tail -n 1 $C/logs/units_s0.log | cut -c1-400)"
( G=4; PORT=18511; crun base base_r 0; crun H1024 H1024 0; crun rH1024 rH1024 0; say "conf set fold 0 done" ) &
( G=5; PORT=18512; crun base base_r 1; crun H1024 H1024 1; crun rH1024 rH1024 1; say "conf set fold 1 done" ) &
wait
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch $C/CONF_DONE
say "conf done: $(grep pooled $C/rreport_$EXP.md)"
