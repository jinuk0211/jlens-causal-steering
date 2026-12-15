#!/bin/bash
# pbfail1215 full episodes (user 12-15 "응 돌려 gpu 0,3,4,5로"): PropensityScore of the three dev-PASS edit arms only (H1024); base and
# random are the existing full-episode rows. Same design as those rows: 321 lane-a6000 screen tasks, set fold f on fold 1-f tasks,
# site prename, official harness, temperature 1 with the same per-call seeds.
#   q4 s0fp256xq4 in ana/pb (E20 settings: ana/pb_serve_v4.py, W 8, PB_MEM 0.45). Output pb/runs/s0fp256xq4_H1024_s<SF>_a6000.
#   g4 s0fp256g4 in pbg/ana/pbf (rbfe settings: W 8, PB_MEM 0.46, pre-call window). Output pbf/runs/s0fp256g4_H1024_s<SF>_a6000.
#   q9 s0fp256 in pbfail1215/q9f/ana (copy of rest1208/q9pb/ana: bf16, LM only, W 24, PB_MEM 0.90, as q9pb3 on A6000); tasks shared by
#   every lane through claim dirs full/claim/s<SF>. Output q9f/ana/pb/runs/pf9_H1024_s<SF>_g<G>s<SLOT>.
# usage: bash pf_full.sh GPU SLOT ROLE, ROLE = q9 | q4:SF | g4:SF. A q4/g4 lane joins the q9 tasks after its own fold.
# A6000 GPUs 0, 3, 4, 5 only. Log pbfail1215/full/logs/full.log. Stop: touch pbfail1215/full/STOP.
G=$1; SLOT=$2; ROLE=$3
PORT=$((18500 + G * 2 + SLOT))
B=/home/project-b/LJW/agentbench2
U=$B/pbfail1215
F=$U/full
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$F/logs/full.log
mkdir -p $F/logs $F/claim/s0 $F/claim/s1
case $G in 0|3|4|5) ;; *) echo "GPU $G not allowed"; exit 2 ;; esac
say() { echo "$(date '+%F %T') ff gpu $G.$SLOT: $*" >> $LG; }
stopchk() { [ -e $F/STOP ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
total_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
source $B/ops/env_ab.sh
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID AB_FORBIDDEN_GPUS=1,2

model_env() {
  unset PB_PRENAME_MODE PB_PRENAME_MAX PB_A PB_DIR PB_MODEL PB_REV PB_NL PB_NN PB_DTYPE PB_LMONLY HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
  case $1 in
    q4) W=$B/ana; D=$W/pb; WK=8; MEM=0.45; SPY=$VPY; RPY=$HPY ;;
    g4) W=$B/pbg/ana; D=$W/pbf; WK=8; MEM=0.46; SPY=$VPY; RPY=$HPY
        export PB_A=$W PB_DIR=$D PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
        export PB_PRENAME_MODE=precall PB_PRENAME_MAX=0 ;;
    q9) W=$U/q9f/ana; D=$W/pb; WK=24; MEM=0.90; SPY=$VPY; RPY=$VPY
        export PB_A=$W PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 PB_DTYPE=bfloat16
        export PB_LMONLY=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 ;;
  esac
  NEED=$(awk -v t=$(total_mb $G) -v m=$MEM 'BEGIN{printf "%d", t * m + 512}')
}

q9_left() {
  local n=0 t
  for t in $(cat $F/list_s0.txt); do [ -d $F/claim/s0/$t ] || n=$((n + 1)); done
  for t in $(cat $F/list_s1.txt); do [ -d $F/claim/s1/$t ] || n=$((n + 1)); done
  echo $n
}
unclaimed() { local n=0 t; for t in $(cat $F/list_s$1.txt); do [ -d $F/claim/s$1/$t ] || n=$((n + 1)); done; echo $n; }

start_server() {  # start_server ARMFILE SF TAG LOG [q9] -> SP; 0 when the server answers, 1 = give up for now, 2 = no q9 work left
  local w=0
  until [ "$(free_mb $G)" -ge $NEED ]; do
    stopchk
    [ "$5" = q9 ] && [ "$(q9_left)" = 0 ] && return 2
    sleep 30; w=$((w + 30))
    [ $((w % 1800)) = 0 ] && say "waiting for $NEED MiB (free $(free_mb $G))"
  done
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  if [ "$(free_mb $G)" -lt $NEED ] || ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
    flock -u 8; exec 8>&-; say "no room / guard2 refused (free $(free_mb $G), need $NEED)"; sleep 90; return 1
  fi
  cd $W || exit 1
  CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=H1024 PB_ARMFILE=$1 PB_EDITPOS=prename PB_SETFOLD=$2 PB_TAG=$3 PB_NSEQ=$WK PB_MEM=$MEM \
    $SPY -u pb_serve_v4.py >> $4 2>&1 8>&- &
  SP=$!
  local ok=0 i
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then
    say "server not up: $3 ($(grep -m1 -iE 'error|memory' $4 | cut -c1-200))"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 120; return 1
  fi
  say "server up $3 pid $SP (PB_MEM $MEM, W $WK) $(grep -h 'hooks:' $4 | tail -1 | cut -c1-120)"
  return 0
}

left_fold() {  # left_fold OUT TF: fold-TF screen a6000 tasks without a clean row in D/runs/OUT.jsonl
  $HPY - $D/runs/$1.jsonl $D/tasks.json $2 <<'EOF'
import hashlib, json, os, sys
ok = set()
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
t = json.load(open(sys.argv[2]))
t = t["tasks"] if isinstance(t, dict) else t
T = [x for x in t if x["lane"] == "a6000" and int(x["fold"]) == int(sys.argv[3]) and int(md5(f"screen|{x['sid']}")[:8], 16) % 4 == 0]
print(sum(x["id"] not in ok for x in T))
EOF
}

small_fold() {  # small_fold MODEL EXP SF
  local M=$1 EXP=$2 SF=$3 TF=$((1 - $3)) pass rc lf
  model_env $M
  local OUT=${EXP}_H1024_s${SF}_a6000
  local CT=$($HPY -c "import json;print(','.join(json.load(open('$D/arms_$EXP.json'))['cats']))")
  [ -e $D/runs/$OUT.full.DONE ] && return 0
  for pass in 1 2 3; do
    stopchk
    start_server arms_$EXP.json $SF full_$OUT $D/logs/serve_full_$OUT.log || continue
    say "full $M $OUT pass $pass (fold-$TF tasks left $(left_fold $OUT $TF))"
    cd $W
    PB_DIR=$D $RPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm H1024 --lane a6000 --fold $TF --cats $CT --subset screen \
      --workers $WK >> $D/logs/run_full_$OUT.log 2>&1
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $D/logs/serve_full_$OUT.log; echo >> $D/logs/serve_full_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    lf=$(left_fold $OUT $TF)
    say "full $M $OUT pass $pass rc=$rc, rows $(nl_of $D/runs/$OUT.jsonl), tasks without a clean row $lf"
    [ "$lf" = 0 ] && { touch $D/runs/$OUT.full.DONE; return 0; }
    sleep 30
  done
  say "full $M $OUT: tasks left after 3 passes ($(left_fold $OUT $TF)), kept as is"
  touch $D/runs/$OUT.full.DONE
}

release_errors() {  # release_errors SF OUT: error rows of tasks with no clean pf9 row lose their claim
  $VPY - $D/runs/$2.jsonl $F/claim/s$1 $D/runs $1 <<'PY'
import json, sys, os, glob
out, cdir, rdir, sf = sys.argv[1:5]
ok = set()
for f in glob.glob(os.path.join(rdir, f"pf9_H1024_s{sf}_g*.jsonl")):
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

q9_fold() {  # q9_fold SF: claim-shared fold, up to 3 passes on this lane; returns 2 when no q9 work is left
  local SF=$1 TF=$((1 - $1)) pass rc nb r
  model_env q9
  local OUT=pf9_H1024_s${SF}_g${G}s${SLOT}
  for pass in 1 2 3; do
    stopchk
    [ "$(unclaimed $SF)" = 0 ] && return 0
    start_server arms_s0fp256.json $SF full_$OUT $D/logs/serve_full_$OUT.log q9; r=$?
    [ $r = 2 ] && return 2
    [ $r != 0 ] && continue
    say "full q9 $OUT pass $pass (unclaimed s$SF $(unclaimed $SF))"
    cd $W
    PB_CLAIM=$F/claim/s$SF PB_ONLY=$F/list_s$SF.txt $RPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm H1024 --lane a6000 \
      --subset screen --fold $TF --workers $WK >> $D/logs/run_full_$OUT.log 2>&1
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $D/logs/serve_full_$OUT.log; echo >> $D/logs/serve_full_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    nb=$(release_errors $SF $OUT)
    say "full q9 $OUT pass $pass rc=$rc, rows $(nl_of $D/runs/$OUT.jsonl), released error tasks $nb"
    [ "$nb" = 0 ] && return 0
  done
}

q9_all() {
  local first=${1:-0} r
  for s in $first $((1 - first)); do q9_fold $s; r=$?; [ $r = 2 ] && break; done
  say "q9: nothing left for this lane (unclaimed $(q9_left))"
}

say "lane up role $ROLE (port $PORT)"
case $ROLE in
  q9) q9_all $((G % 2)) ;;
  q4:*) small_fold q4 s0fp256xq4 ${ROLE#q4:}; q9_all ${ROLE#q4:} ;;
  g4:*) small_fold g4 s0fp256g4 ${ROLE#g4:}; q9_all ${ROLE#g4:} ;;
esac
say "exit"
