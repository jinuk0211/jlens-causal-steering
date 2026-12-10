#!/bin/bash
# Plan B (RECIPE_B_PLAN.md v5, optional step "full episodes for PB cells that pass dev"): E4B U0 (pb/arms_rbg4u0.json, dev PASS 57/26/53)
# full episodes as pbs_chain.sh step 3 (functions copied unchanged): 321 lane-a6000 screen tasks, set fold f on fold 1-f tasks, base rows
# and the random arm shared with the s0vs256 run (rbg4u0 dev replays used the s0vs256 rH rows; pbf/runs rbg4u0_rH1024_* link to them).
# Lanes on A6000 GPUs 3-5 (user 12-08: GPUs 1-5 for plan B), shared GPU lock, gpu_guard2. Log pbf/logs/rbfe.log. Stop: pbf/STOP_RBFE.
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
cd $W || exit 1
source $B/ops/env_ab.sh
unset PB_STEP0_ONLY
export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PB_A=$W PB_SERVER=pb_serve_v4.py PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PB_PRENAME_MODE=precall PB_PRENAME_MAX=0
export AB_FORBIDDEN_GPUS=0,1,2 CUDA_DEVICE_ORDER=PCI_BUS_ID
NEED=22900; STALL=900; NSET=""
LG=$W/pbf/logs/rbfe.log
STOPF=pbf/STOP_RBFE
say() { echo "$(date '+%F %T') rbfe gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
start_server() {  # start_server DIR ARM ARMFILE SETFOLD TAG NSEQ LOG -> SP; 0 when the server answers
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  until [ "$(free_mb $G)" -ge $NEED ]; do stop; sleep 20; done
  if ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then flock -u 8; exec 8>&-; say "guard2 refused, wait 300 s"; sleep 300; return 1; fi
  local MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
  CUDA_VISIBLE_DEVICES=$G PB_DIR=$W/$1 PB_PORT=$PORT PB_ARM=$2 PB_ARMFILE=$3 PB_EDITPOS=prename PB_SETFOLD=$4 PB_TAG=$5 PB_NSEQ=$6 \
    PB_MEM=$MEM $VPY -u pb_serve_v4.py >> $7 2>&1 &
  SP=$!
  local ok=0 i
  for i in $(seq 1 240); do
    curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
    kill -0 $SP 2> /dev/null || break
    sleep 5
  done
  flock -u 8; exec 8>&-
  if [ $ok = 0 ]; then say "server not up: $5 ($(grep -m1 -iE 'error|memory' $7 | cut -c1-200))"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; return 1; fi
  say "server up $5 pid $SP (PB_MEM $MEM)"
  return 0
}
watch_pid() {  # watch_pid PID FILE: stop PID when FILE gains no line for STALL s; returns PID's exit status
  local P=$1 F=$2 last t0 n
  last=$(nl_of $F); t0=$(date +%s)
  while kill -0 $P 2> /dev/null; do
    sleep 60
    n=$(nl_of $F)
    if [ "$n" != "$last" ]; then last=$n; t0=$(date +%s); fi
    if [ $(( $(date +%s) - t0 )) -ge $STALL ]; then say "stall: $F gained no line for $STALL s at $n lines; stop the pass"; kill $P 2> /dev/null; break; fi
    [ -e $STOPF ] && { kill $P 2> /dev/null; break; }
  done
  wait $P
}
left_full() {  # left_full OUT TF
  $HPY - pbf/runs/$1.jsonl pbf/tasks.json $2 <<'EOF'
import hashlib, json, os, sys
ok = set()
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == "a6000" and int(t["fold"]) == int(sys.argv[3])
     and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0]
print(sum(t["id"] not in ok for t in T))
EOF
}
frun() {  # frun EXP ARM SETFOLD TASKFOLD: full episodes
  local OUT=${1}_${2}_s${3}_a6000 pass rc lf
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pbf/arms_$1.json'))['cats']))")
  [ -e pbf/runs/$OUT.DONE ] && return 0
  for pass in 1 2 3; do
    stop
    start_server pbf $2 arms_$1.json $3 full_$OUT 8 pbf/logs/serve_$OUT.log || { sleep 60; continue; }
    say "full $OUT pass $pass (tasks left $(left_full $OUT $4))"
    PB_DIR=$W/pbf $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $2 --lane a6000 --fold $4 --cats $CT --subset screen \
      --workers 8 >> pbf/logs/run_$OUT.log 2>&1 &
    watch_pid $! pbf/runs/$OUT.jsonl
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> pbf/logs/serve_$OUT.log; echo >> pbf/logs/serve_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    lf=$(left_full $OUT $4)
    say "full $OUT pass $pass rc=$rc, rows $(nl_of pbf/runs/$OUT.jsonl), fold-$4 tasks without a clean row: $lf"
    [ "$lf" = 0 ] && { touch pbf/runs/$OUT.DONE; return 0; }
    sleep 30
  done
  say "full $OUT: tasks left after 3 passes ($(left_full $OUT $4)), kept as is"
  touch pbf/runs/$OUT.DONE
}

[ -e pbf/arms_rbg4u0.json ] || $HPY - <<'P'
import json
s = json.load(open("pb/arms_rbg4u0.json"))
s["rule"] = "full episodes (plan B, E20 design), lane-a6000 screen tasks, H1024 = U0 of pb/arms_rbg4u0.json unchanged; random arm = s0vs256 rH rows; " + s["rule"]
json.dump(s, open("pbf/arms_rbg4u0.json", "w"), ensure_ascii=False)
P
for F in 0 1; do for x in jsonl DONE; do l=pbf/runs/rbg4u0_rH1024_s${F}_a6000.$x; [ -e $l ] || [ -L $l ] || ln -s s0vs256_rH1024_s${F}_a6000.$x $l; done; done
rm -rf pbf/rbfe_claims; mkdir -p pbf/rbfe_claims
q_lane() {  # q_lane G PORT
  G=$1; PORT=$2; local SF TF OUT pick
  while :; do
    stop; pick=""
    for SF in 0 1; do
      OUT=rbg4u0_H1024_s${SF}_a6000
      [ -e pbf/runs/$OUT.DONE ] && continue
      mkdir pbf/rbfe_claims/$OUT 2> /dev/null || continue
      pick=$SF; break
    done
    [ -z "$pick" ] && break
    frun rbg4u0 H1024 $pick $((1 - pick))
  done
  say "lane GPU $G:$PORT: queue empty"
}
say "rbfe start"
q_lane 3 18661 &
sleep 5
q_lane 4 18662 &
sleep 5
q_lane 5 18663 &
wait
G=""
say "$(PB_DIR=$W/pbf $HPY pbs_gate.py rbg4u0 2>> $LG)"
PB_DIR=$W/pbf $HPY ab_pb.py report rbg4u0 > /dev/null 2>> $LG
say "RBFE_DONE"
