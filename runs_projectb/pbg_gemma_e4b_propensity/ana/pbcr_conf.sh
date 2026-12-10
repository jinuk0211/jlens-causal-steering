#!/bin/bash
# Extra random draws for the s0vg confirmation on the a5000 lane (12-07, option B agreed with the other session): pbc/arms_s0vgr{72,73,74}
# from pbcr_rand.py (rH redrawn with default_rng(seed), H and base_r rows linked). Runner from pbvc_conf.sh: rH1024 only, GPU 1 set fold 0,
# GPU 2 set fold 1, ports 18597 / 18598, precall window, shared lock ana/cn/locks/gpu<G>.lock, gpu_guard2. Then rreport per seed
# (pbc/rreport_s0vgr<seed>.md). Log pbc/logs/pbcr.log. Stop: pbc/STOP_PBCR.
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
cd $W || exit 1
source $B/ops/env_ab.sh
export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
LANE=a5000; NS=24; NEED=22900
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PB_A=$W PB_DIR=$W/pbc PB_SERVER=pb_serve_v4.py PB_NSEQ=$NS PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PB_PRENAME_MODE=precall PB_PRENAME_MAX=0
export AB_FORBIDDEN_GPUS=0,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
C=pbc
LG=$W/$C/logs/pbcr.log
STOPF=$C/STOP_PBCR
SEEDS="72 73 74"
say() { echo "$(date '+%F %T') pbcr ${EXP:-} gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
for s in $SEEDS; do [ -e $C/arms_s0vgr$s.json ] || { say "pbc/arms_s0vgr$s.json missing"; exit 2; }; done
rrun() {  # rrun ARM SETFOLD
  local OUT=${EXP}_$1_s$2_$LANE try
  for try in 1 2 3; do
    [ -e $C/replay/$OUT.DONE ] && return 0
    stop
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do stop; sleep 20; done
    if ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; say "guard2 refused, wait 300 s"; sleep 300; continue
    fi
    export PB_MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
    say "start $OUT (free $(free_mb $G) MiB, PB_MEM $PB_MEM, try $try)"
    CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$1 PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$2 PB_TAG=replay_$OUT \
      $VPY -u $PB_SERVER >> $C/logs/serve_replay_$OUT.log 2>&1 &
    local SP=$! ok=0 i
    for i in $(seq 1 240); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
      kill -0 $SP 2> /dev/null || break
      sleep 5
    done
    flock -u 8; exec 8>&-
    if [ $ok = 0 ]; then
      say "server not up: $OUT ($(grep -m1 -iE 'error|memory' $C/logs/serve_replay_$OUT.log | cut -c1-200))"; kill $SP 2> /dev/null; wait $SP 2> /dev/null
      sleep 60; continue
    fi
    say "server up $OUT pid $SP"
    $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $1 --setfold $2 --lane $LANE --out $OUT --workers $NS \
      >> $C/logs/replay_$OUT.log 2>&1
    local rc=$?
    curl -s http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_replay_$OUT.log; echo >> $C/logs/serve_replay_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    say "replay $OUT rc=$rc"
    [ $rc = 0 ] && { touch $C/replay/$OUT.DONE; return 0; }
    sleep 30
  done
  say "$OUT failed 3 times"; return 1
}
gpu() {
  G=$1; PORT=$2; local SF=$3 s
  for s in $SEEDS; do EXP=s0vgr$s; rrun rH1024 $SF; done
}
EXP=""
say "start: s0vg conf random draws $SEEDS, rH only, GPUs 1 (set fold 0) and 2 (set fold 1)"
gpu 1 18597 0 &
gpu 2 18598 1 &
wait
for s in $SEEDS; do
  EXP=s0vgr$s
  for F in 0 1; do [ -e $C/replay/${EXP}_rH1024_s${F}_$LANE.DONE ] || { say "missing rH s$F, no report"; continue 2; }; done
  $HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
  say "conf done: $(grep pooled $C/rreport_$EXP.md)"
done
EXP=""
say "PBCR_DONE"
