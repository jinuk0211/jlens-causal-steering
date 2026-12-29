#!/bin/bash
# PB confirmation on the a5000 lane (as 4B: dev on lane a6000, confirmation of the same sets on the other lane's tasks).
# bash pbconf_chain.sh g|9   g = Gemma-4-E4B (pbg/ana, arms_s0nm64g), 9 = Qwen3.5-9B (pb9/ana, arms_s0nm64). GPUs 1 and 2 (A5000).
# Waits for the dev chain of the model (CHAING_DONE / CHAIN9_DONE). In <workdir>/pbc: base = every lane-a5000 task, step 0 only, fold 0 on
# GPU 1 and fold 1 on GPU 2 -> units s0 from these rows -> replay base_r, H1024, rH1024 with the dev sets unchanged (arms file copied; set
# fold 0 edits fold-1 units on GPU 1, set fold 1 edits fold-0 units on GPU 2) -> rreport. Stop file pbc/STOP. Log pbc/logs/conf.log.
T=$1
B=/home/project-b/LJW/agentbench2
case $T in
  g) W=$B/pbg/ana; EXP=s0nm64g; DEVDONE=pb/CHAING_DONE; NS=24; MEM=0.92; P0=18481
     export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 ;;
  9) W=$B/pb9/ana; EXP=s0nm64; DEVDONE=pb/CHAIN9_DONE; NS=12; MEM=0.95; P0=18491
     export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 ;;
  *) echo "usage: pbconf_chain.sh g|9"; exit 2 ;;
esac
cd $W || exit 1
source $B/ops/env_ab.sh
LANE=a5000
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PB_A=$W PB_DIR=$W/pbc PB_SERVER=pb_serve_v4.py PB_MEM=$MEM PB_NSEQ=$NS PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export AB_FORBIDDEN_GPUS=0,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
C=pbc
mkdir -p $C/runs $C/logs $C/replay
LG=$W/$C/logs/conf.log
say() { echo "$(date '+%F %T') conf $T gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $C/STOP ] && { say "STOP"; exit 0; }; }
guard() { bash $B/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "start: waiting for $DEVDONE"
until [ -e $DEVDONE ]; do stop; sleep 60; done
G0=${CONF_G0:-1}; G1=${CONF_G1:-2}
gfree() { local g u; for g in $G0 $G1; do u=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $g); nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$u" && return 1; done; return 0; }
until gfree; do stop; sleep 30; done
[ -e $C/tasks.json ] || cp pb/tasks.json $C/
[ -e $C/scen ] || ln -s $B/ana/pb/scen $C/scen
[ -e $C/data ] || ln -s $B/ana/pb/data $C/data
[ -e $C/arms_$EXP.json ] || python3 - $EXP <<'EOF'
import json, sys
e = sys.argv[1]
s = json.load(open(f"pb/arms_{e}.json"))
s["rule"] = "confirmation on lane a5000 with the dev sets unchanged (pb/arms_%s.json); " % e + s["rule"]
json.dump(s, open(f"pbc/arms_{e}.json", "w"), ensure_ascii=False)
EOF
say "dev done, GPUs $G0 $G1 free; arms copied from pb/arms_$EXP.json"

up() {  # up TAG ARM SETFOLD EDITPOS (base run: pressure = the dev base runs' setting, CUDA graphs on; replays: prename as pb_lib)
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
base_fold() {
  local F=$1 OUT=base_${LANE}_f$1
  [ -e $C/runs/$OUT.DONE ] && return 0
  stop; guard
  up $OUT base || exit 4
  PB_STEP0_ONLY=1 $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm base --lane $LANE --fold $F --workers $NS \
    >> $C/logs/run_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_$OUT.log; echo >> $C/logs/serve_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "$OUT rc=$rc $(tail -n 1 $C/logs/run_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch $C/runs/$OUT.DONE
}
rrun() {  # rrun SERVER_ARM ROW_ARM SETFOLD
  local OUT=${EXP}_$2_s$3_$LANE
  [ -e $C/replay/$OUT.DONE ] && return 0
  stop; guard
  if [ "$1" = base ]; then up replay_$OUT base $3 prename || exit 4; else up replay_$OUT $1 $3 prename || exit 4; fi
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $2 --setfold $3 --lane $LANE --out $OUT --workers $NS \
    >> $C/logs/replay_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_replay_$OUT.log; echo >> $C/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc $(tail -n 1 $C/logs/replay_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch $C/replay/$OUT.DONE
}

if [ $G0 = $G1 ]; then
  ( G=$G0; PORT=$P0; base_fold 0 && base_fold 1 ); RA=$?; RB=0
else
  ( G=$G0; PORT=$P0; base_fold 0 ) & A=$!
  ( G=$G1; PORT=$((P0 + 1)); base_fold 1 ) & Bp=$!
  wait $A; RA=$?; wait $Bp; RB=$?
fi
[ $RA = 0 ] && [ $RB = 0 ] || { say "stopped after the base step (rc $RA $RB)"; exit 5; }
stop
[ -e $C/units_s0.json ] || $HPY -u ab_pb.py units s0 >> $C/logs/units_s0.log 2>&1 || { say "units failed"; exit 6; }
say "units: $(tail -n 1 $C/logs/units_s0.log | cut -c1-400)"
rset() { G=$1; PORT=$2; rrun base base_r $3; rrun H1024 H1024 $3; rrun rH1024 rH1024 $3; say "set fold $3 done"; }
if [ $G0 = $G1 ]; then
  ( rset $G0 $P0 0 && rset $G0 $P0 1 )
else
  ( rset $G0 $P0 0 ) &
  ( rset $G1 $((P0 + 1)) 1 ) &
  wait
fi
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch $C/CONF_DONE
say "conf done: $(grep pooled $C/rreport_$EXP.md)"
