#!/bin/bash
# 12-04 04:5x: 9B confirmation, the edited replays moved to the idle A6000s. The pbconf_chain.sh 9 bash processes are stopped by hand
# (their base_r replays on GPUs 1 and 2 keep running: pb_replay pids $1 $2, servers $3 $4); this script marks them DONE when their log
# ends with PB_REPLAY_DONE and stops their servers. H1024 s0 on GPU 3, H1024 s1 on GPU 4, rH1024 s0 on GPU 5, then rH1024 s1 on GPU 3
# (A6000: MEM 0.90, 32 sequences as the dev chain). Same arms file (pbc/arms_s0nm64.json = dev sets), same pb_replay/pb_serve_v4.
# When all six are DONE: rreport s0nm64, pbc/CONF_DONE. Log pbc/logs/conf.log, stop file pbc/STOP.
B=/home/project-b/LJW/agentbench2
W=$B/pb9/ana
cd $W || exit 1
source $B/ops/env_ab.sh
EXP=s0nm64; LANE=a5000; C=pbc
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
export PB_A=$W PB_DIR=$W/pbc PB_SERVER=pb_serve_v4.py PB_MEM=0.90 PB_NSEQ=32 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export AB_FORBIDDEN_GPUS=0,1,2 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=g12
NS=32
LG=$W/$C/logs/conf.log
say() { echo "$(date '+%F %T') conf9_fast gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $C/STOP ] && { say "STOP"; exit 0; }; }
guard() { bash $B/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
up() {
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$2 PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$3 PB_TAG=$1 \
    $VPY -u $PB_SERVER >> $C/logs/serve_$1.log 2>&1 &
  SP=$!
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && return 0
    kill -0 $SP 2> /dev/null || { say "server died before ready: $1 ($(grep -m1 -iE 'error|memory' $C/logs/serve_$1.log | cut -c1-200))"; return 4; }
    sleep 5
  done
  say "server not ready after 20 min: $1"; kill $SP; return 4
}
rrun() {  # rrun ARM SETFOLD (edited arms; server arm = row arm)
  local OUT=${EXP}_$1_s$2_$LANE
  [ -e $C/replay/$OUT.DONE ] && return 0
  stop; guard
  up replay_$OUT $1 $2 || exit 4
  say "server up replay $OUT pid $SP port $PORT"
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $1 --setfold $2 --lane $LANE --out $OUT --workers $NS \
    >> $C/logs/replay_$OUT.log 2>&1
  local rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_replay_$OUT.log; echo >> $C/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc $(tail -n 1 $C/logs/replay_$OUT.log)"
  [ $rc = 0 ] || exit 5
  touch $C/replay/$OUT.DONE
}
adopt() {  # adopt SETFOLD REPLAY_PID SERVER_PID PORT: the base_r replay started by pbconf_chain.sh
  local OUT=${EXP}_base_r_s$1_$LANE
  while kill -0 $2 2> /dev/null; do sleep 20; done
  curl -s http://127.0.0.1:$4/pb_stats >> $C/logs/serve_replay_$OUT.log; echo >> $C/logs/serve_replay_$OUT.log
  kill $3 2> /dev/null
  if tail -n 1 $C/logs/replay_$OUT.log | grep -q PB_REPLAY_DONE; then
    touch $C/replay/$OUT.DONE; say "adopted replay $OUT done: $(tail -n 1 $C/logs/replay_$OUT.log)"
  else
    say "adopted replay $OUT ended without PB_REPLAY_DONE"
  fi
}
say "start: base_r s0/s1 stay on GPUs 1/2 (pids $1 $2), edited replays on GPUs 3, 4, 5"
( adopt 0 $1 $3 18491 ) &
( adopt 1 $2 $4 18492 ) &
( G=3; PORT=18493; rrun H1024 0 && rrun rH1024 1 ) &
( G=4; PORT=18494; rrun H1024 1 ) &
( G=5; PORT=18495; rrun rH1024 0 ) &
wait
for a in base_r H1024 rH1024; do for s in 0 1; do
  [ -e $C/replay/${EXP}_${a}_s${s}_$LANE.DONE ] || { say "missing ${a} s${s}; no report"; exit 6; }
done; done
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch $C/CONF_DONE
say "conf done: $(grep pooled $C/rreport_$EXP.md)"
