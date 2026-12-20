#!/bin/bash
# Post-hoc ablation lane (12-04 05:5x, until 10:00). bash abl_lane.sh GPU PORT
# Pops the first job of abl/q_<own type>.txt, else of the other type's queue (flock abl/q.lock). Job line: MODEL DIR EXP ARM SETFOLD LANE
#   MODEL 9 = Qwen3.5-9B in pb9/ana, g = Gemma-4-E4B in pbg/ana; DIR pb (dev tasks, lane a6000) or pbc (confirmation tasks, lane a5000).
# Runs pb_serve_v4 (prename, the arms file of EXP) + pb_replay as the chains do; DONE marker in DIR/replay. Stops at abl/STOP or 10:00
# (no job is started after 09:30). Log abl/logs/lanes.log.
G=$1; PORT=$2
export AB_FORBIDDEN_GPUS=0
B=/home/project-b/LJW/agentbench2
A=$B/abl
mkdir -p $A/logs
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$A/logs/lanes.log
say() { echo "$(date '+%F %T') lane $G: $*" >> $LG; }
case $G in 1|2) OWN=a5000; OTH=a6000 ;; 3|4|5) OWN=a6000; OTH=a5000 ;; *) echo "GPU $G not allowed"; exit 2 ;; esac
pop() {
  flock $A/q.lock python3 - $A/q_$OWN.txt $A/q_$OTH.txt <<'PY'
import sys, os
for q in sys.argv[1:]:
    if not os.path.exists(q):
        continue
    lines = [l for l in open(q).read().splitlines() if l.strip()]
    if lines:
        open(q, "w").write("\n".join(lines[1:]) + ("\n" if lines[1:] else ""))
        print(lines[0])
        break
PY
}
say "start ($OWN)"
while true; do
  [ -e $A/STOP2 ] && { say "STOP2"; break; }
  [ "$(date +%H%M)" -ge 0930 ] && [ "$(date +%H%M)" -lt 1200 ] && { say "09:30: no new job"; break; }
  JOB=$(pop)
  [ -z "$JOB" ] && { sleep 60; continue; }
  set -- $JOB
  M=$1; D=$2; EXP=$3; ARM=$4; SF=$5; LANE=$6
  if [ $M = 9 ]; then
    W=$B/pb9/ana; export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 AB_PLATFORM=g12
    if [ $OWN = a6000 ]; then NS=32; MEM=0.90; else NS=12; MEM=0.95; fi
  else
    W=$B/pbg/ana; export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 AB_PLATFORM=pbg
    if [ $OWN = a6000 ]; then NS=32; MEM=0.90; else NS=24; MEM=0.92; fi
  fi
  OUT=${EXP}_${ARM}_s${SF}_$LANE
  if [ -e $W/$D/replay/$OUT.DONE ]; then say "skip $M $D $OUT (DONE)"; continue; fi
  bash $B/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G; job back"; flock $A/q.lock sh -c "echo '$JOB' >> $A/q_$OWN.txt"; sleep 120; continue; }
  cd $W || exit 1
  source $B/ops/env_ab.sh
  export PB_A=$W PB_DIR=$W/$D PB_SERVER=pb_serve_v4.py PB_MEM=$MEM PB_NSEQ=$NS PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
  export CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=0
  say "start $M $D $OUT (NS $NS)"
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$SF PB_TAG=replay_$OUT \
    $VPY -u pb_serve_v4.py >> $D/logs/serve_replay_$OUT.log 2>&1 &
  SP=$!
  ok=0
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  if [ $ok = 0 ]; then say "server failed: $OUT ($(grep -m1 -iE 'error|memory' $D/logs/serve_replay_$OUT.log | cut -c1-200))"; kill $SP 2> /dev/null; continue; fi
  $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $EXP --arm $ARM --setfold $SF --lane $LANE --out $OUT --workers $NS \
    >> $D/logs/replay_$OUT.log 2>&1
  rc=$?
  curl -s http://127.0.0.1:$PORT/pb_stats >> $D/logs/serve_replay_$OUT.log; echo >> $D/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  [ $rc = 0 ] && touch $D/replay/$OUT.DONE
  say "done rc=$rc $M $D $OUT: $(tail -n 1 $D/logs/replay_$OUT.log | cut -c1-160)"
done
say "exit"
