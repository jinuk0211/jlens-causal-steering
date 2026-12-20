#!/bin/bash
# pbfail1215 full episodes, 4B arm s0fp256xq4 with tasks shared by claims (12-15 16:2x, before any 4B verdict): the edited 4B episodes
# run all 13 steps (E20 H mean 847 s per task at W 8), so one lane per fold would end near 21:00 while the 9B and E4B lanes free their
# GPUs by about 18:00. Same server (ana/pb_serve_v4.py), arms, site, W 8 and PB_MEM 0.45 as pf_full.sh; runner ana/pb_run_claim.py =
# ana/pb_run.py plus a claim directory per task (code/pf_q4claim_patch.py), nothing else changed. Output
# ana/pb/runs/s0fp256xq4_H1024_s<SF>_a6000_c<G><SLOT>.jsonl. usage: bash pf_q4c.sh GPU SLOT. Stop: touch pbfail1215/full/STOP.
G=$1; SLOT=$2
PORT=$((18520 + G * 2 + SLOT))
B=/home/project-b/LJW/agentbench2
U=$B/pbfail1215
F=$U/full
W=$B/ana
D=$W/pb
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$F/logs/full.log
EXP=s0fp256xq4
WK=8; MEM=0.45
case $G in 0|3|4|5) ;; *) echo "GPU $G not allowed"; exit 2 ;; esac
say() { echo "$(date '+%F %T') q4c gpu $G.$SLOT: $*" >> $LG; }
stopchk() { [ -e $F/STOP ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
total_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
source $B/ops/env_ab.sh
unset PB_PRENAME_MODE PB_PRENAME_MAX PB_A PB_DIR PB_MODEL PB_REV PB_NL PB_NN PB_DTYPE PB_LMONLY HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=1,2
NEED=$(awk -v t=$(total_mb $G) -v m=$MEM 'BEGIN{printf "%d", t * m + 512}')
CT=$($HPY -c "import json;print(','.join(json.load(open('$D/arms_$EXP.json'))['cats']))")
mkdir -p $F/claim4/s0 $F/claim4/s1

unclaimed() { local n=0 t; for t in $(cat $F/list_s$1.txt); do [ -d $F/claim4/s$1/$t ] || n=$((n + 1)); done; echo $n; }

release_errors() {  # release_errors SF OUT
  $HPY - $D/runs/$2.jsonl $F/claim4/s$1 $D/runs $1 <<'PY'
import json, sys, os, glob
out, cdir, rdir, sf = sys.argv[1:5]
ok = set()
for f in glob.glob(os.path.join(rdir, f"s0fp256xq4_H1024_s{sf}_a6000*.jsonl")):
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

start_server() {  # start_server SF TAG LOG -> SP; 0 up, 1 retry, 2 nothing left
  local w=0
  until [ "$(free_mb $G)" -ge $NEED ]; do
    stopchk
    [ "$(unclaimed 0)" = 0 ] && [ "$(unclaimed 1)" = 0 ] && return 2
    sleep 30; w=$((w + 30))
    [ $((w % 1800)) = 0 ] && say "waiting for $NEED MiB (free $(free_mb $G))"
  done
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  if [ "$(free_mb $G)" -lt $NEED ] || ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-; say "no room / guard2 refused (free $(free_mb $G), need $NEED)"; sleep 90; return 1
  fi
  cd $W || exit 1
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=H1024 PB_ARMFILE=arms_$EXP.json PB_EDITPOS=prename PB_SETFOLD=$1 PB_TAG=$2 PB_NSEQ=$WK PB_MEM=$MEM \
    $VPY -u pb_serve_v4.py >> $3 2>&1 8>&- &
  SP=$!
  local ok=0 i
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then
    say "server not up: $2 ($(grep -m1 -iE 'error|memory' $3 | cut -c1-200))"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 120; return 1
  fi
  say "server up $2 pid $SP (PB_MEM $MEM, W $WK) $(grep -h 'hooks:' $3 | tail -1 | cut -c1-120)"
  return 0
}

q4_fold() {  # q4_fold SF; returns 2 when no 4B task is left unclaimed
  local SF=$1 TF=$((1 - $1)) pass rc nb r
  local OUT=${EXP}_H1024_s${SF}_a6000_c$G$SLOT
  for pass in 1 2 3; do
    stopchk
    [ "$(unclaimed $SF)" = 0 ] && return 0
    start_server $SF full_$OUT $D/logs/serve_full_$OUT.log; r=$?
    [ $r = 2 ] && return 2
    [ $r != 0 ] && continue
    say "full q4c $OUT pass $pass (unclaimed s$SF $(unclaimed $SF))"
    cd $W
    PB_CLAIM=$F/claim4/s$SF $HPY -u pb_run_claim.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm H1024 --lane a6000 --fold $TF --cats $CT \
      --subset screen --workers $WK >> $D/logs/run_full_$OUT.log 2>&1
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $D/logs/serve_full_$OUT.log; echo >> $D/logs/serve_full_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    nb=$(release_errors $SF $OUT)
    say "full q4c $OUT pass $pass rc=$rc, rows $(nl_of $D/runs/$OUT.jsonl), released error tasks $nb"
    [ "$nb" = 0 ] && return 0
  done
}

say "lane up (port $PORT)"
first=$(( (G + SLOT) % 2 ))
for s in $first $((1 - first)); do q4_fold $s; [ $? = 2 ] && break; done
say "q4c: nothing left for this lane (unclaimed $(unclaimed 0) $(unclaimed 1)); exit"
