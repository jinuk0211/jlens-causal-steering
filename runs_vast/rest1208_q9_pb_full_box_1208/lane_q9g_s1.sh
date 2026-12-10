#!/bin/bash
# rest1208 B, v2 set-fold-1 phases (16:3x): H_s1 and rH_s1 were deferred (claims pre-made, listed in q9g/deferred_<phase>.txt) so the
# set-fold-0 phases (fold-1 tasks) finish first; base on the fold-0 tasks too (deferred_base.txt). The first lane here releases the deferred claims (lock q9g/s1_release), others wait.
# Phases: base (all 321 tasks), H1024 set fold 0 (fold-1 tasks), H1024 set fold 1 (fold-0 tasks), rH1024 seed 72 likewise. Every GPU
# goes through the phases in order and takes unclaimed tasks; tasks with rows from v1 (q9f_*_c*.jsonl) are pre-claimed. A task whose row
# has an error is released and rerun (up to 3 passes). Same server, harness, arms and settings as v1; W per GPU 8. Output
# pb/runs/q9g_<arm>_s<SF>_g<G>.jsonl. Then the GPU takes D1 jobs. usage: bash lane_q9g.sh GPU. Stop: touch /workspace/pbq/STOP.
G=$1; PORT=$((18400 + G)); W=${Q9_W:-8}; MEM=${Q9_MEM:-0.95}
S=/workspace/pbq; A=$S/ana; LG=$S/logs/lane_q9g_g$G.log; PY=$S/.venv/bin/python
source $S/env_q9f.sh
export CUDA_VISIBLE_DEVICES=$G
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
unclaimed() { local n=0; for t in $(cat $S/q9g/list_$1.txt); do [ -d $S/q9g/claim/$1/$t ] || n=$((n + 1)); done; echo $n; }
release_errors() {
  $PY - $A/pb/runs/$1.jsonl $S/q9g/claim/$2 $A/pb/runs <<'PY'
import json, sys, os, glob
out, cdir, rdir = sys.argv[1:4]
arm = os.path.basename(out).split("_")[1]
ok = set()
for f in glob.glob(os.path.join(rdir, f"q9[fg]_{arm}_*.jsonl")):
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
  local TAG=q9g_${ARM}_s${SF}_g$G FO=""
  [ "$FOLD" != all ] && FO="--fold $FOLD"
  for pass in 1 2 3; do
    [ -f $S/STOP ] && { say STOP; exit 0; }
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
    say "server up $TAG ($PH pass $pass, unclaimed $(unclaimed $PH)) $(grep -h 'hooks:' $S/logs/serve_$TAG.log | tail -1 | cut -c1-110)"
    PB_CLAIM=$S/q9g/claim/$PH PB_ONLY=$S/q9g/list_$PH.txt $PY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $TAG --arm $ARM --lane a6000 \
      --subset screen $FO --workers $W >> $S/logs/run_$TAG.log 2>&1
    local rc=$?
    curl -s http://127.0.0.1:$PORT/pb_stats >> $S/logs/serve_$TAG.log; echo >> $S/logs/serve_$TAG.log
    kill $SP; wait $SP 2> /dev/null
    local nb=$(release_errors $TAG $PH)
    say "$TAG pass $pass rc=$rc, released error tasks: $nb"
    [ "$nb" = 0 ] && return 0
  done
}
say "s1 lane start pid $$"
if mkdir $S/q9g/s1_release 2> /dev/null; then
  for ph in base H_s1 rH_s1; do for t in $(cat $S/q9g/deferred_$ph.txt); do rmdir $S/q9g/claim/$ph/$t 2> /dev/null; done; done
  touch $S/q9g/s1_released; say "released deferred s1 claims"
fi
for i in $(seq 1 60); do [ -f $S/q9g/s1_released ] && break; sleep 5; done
phase base base arms_s0nm64.json pressure 0 all || exit 4
phase H_s1 H1024 arms_s0nm64.json prename 1 0 || exit 4
phase rH_s1 rH1024 arms_s0nm64r72.json prename 1 0 || exit 4
say "s1 phases done or claimed"
