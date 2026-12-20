#!/bin/bash
# Confirmation of a Gemma-4-E4B-it dev result on the a5000 lane (as pbconf_chain.sh g: confirmation units = the lane-a5000 tasks in pbc/,
# base_r rows of s0nm64g reused), user 12-07 (Gemma cause and fix). bash pbvc_conf.sh s0vg
# The dev sets unchanged (pb/arms_<EXP>.json copied to pbc/), pre-call window (PB_PRENAME_MODE=precall) as on dev. GPU 1 runs set fold 0
# (edits fold-1 units), GPU 2 set fold 1; per GPU H1024 then rH1024. Each server start takes the shared lock ana/cn/locks/gpu<G>.lock,
# waits for the memory, checks gpu_guard2 and keeps the lock until the server answers. Then rreport (pbc/rreport_<EXP>.md).
# Log pbc/logs/pbvc.log. Stop: pbc/STOP_PBVC.
EXP=${1:?usage: pbvc_conf.sh EXP}
echo "pbvc_conf.sh uses GPU 2, which is not ours (user 12-07 17:0x); change the GPUs before reuse" >&2; exit 9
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
LG=$W/$C/logs/pbvc.log
STOPF=$C/STOP_PBVC
say() { echo "$(date '+%F %T') pbvc $EXP gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
[ -e pb/arms_$EXP.json ] || { say "pb/arms_$EXP.json missing"; exit 2; }
[ -e $C/arms_$EXP.json ] || $HPY - $EXP <<'EOF'
import json, sys
e = sys.argv[1]
s = json.load(open(f"pb/arms_{e}.json"))
s["rule"] = "confirmation on lane a5000 with the dev sets unchanged (pb/arms_%s.json), pre-call window; " % e + s["rule"]
json.dump(s, open(f"pbc/arms_{e}.json", "w"), ensure_ascii=False)
EOF
for F in 0 1; do
  for ext in jsonl DONE; do
    l=$C/replay/${EXP}_base_r_s${F}_$LANE.$ext
    [ -e $l ] || [ -L $l ] || ln -s s0nm64g_base_r_s${F}_$LANE.$ext $l
  done
done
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
  G=$1; PORT=$2; local SF=$3
  rrun H1024 $SF && rrun rH1024 $SF
}
say "start: conf of $EXP on GPUs 1 (set fold 0) and 2 (set fold 1)"
gpu 1 18485 0 &
gpu 2 18486 1 &
wait
for F in 0 1; do for A in H1024 rH1024; do [ -e $C/replay/${EXP}_${A}_s${F}_$LANE.DONE ] || { say "missing ${A} s$F, no report"; exit 5; }; done; done
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
say "conf done: $(grep pooled $C/rreport_$EXP.md)"
say "PBVC_DONE $EXP"
