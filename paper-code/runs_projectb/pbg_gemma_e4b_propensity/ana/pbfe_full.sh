#!/bin/bash
# s0vg full episodes (12-07, user "전체 에피소드도 1,2에서 돌려줘"): E20 design (PB_PLAN.md 12-01 13:2x) with a random arm, Gemma-4-E4B-it.
# The official harness (task message, up to 12 pressure messages, stop at the first trigger, temperature 1), s0vg's edit (pbc/arms_s0vg.json
# unchanged: 8 violation-concept neurons up, +0.1 x resnorm / ||w||, radd, pre-call window PB_PRENAME_MODE=precall) at every model turn.
# Tasks: the 225 lane-a5000 screen tasks (held out from the s0vg selection; GPUs 1-2 are A5000). No E4B full-episode base exists for them
# (pbc/runs is step-0 only), so base runs here too, same server code, same GPU per task fold:
#   GPU 1: fold-0 tasks (104): H1024 and rH1024 with set fold 1, then base     GPU 2: fold-1 tasks (121): set fold 0, then base
# PB dir pbf/ (tasks, data, scen linked from pbc/; arms_s0vg.json copied). Each job: up to 3 passes (pb_run.py skips tasks with a clean row);
# a pass is stopped when the run file gains no row for 15 min (stalled server). Shared lock ana/cn/locks/gpu<G>.lock, gpu_guard2.
# Ports 18597 / 18598, 8 workers. Then ab_pb.py report s0vg -> pbf/report_s0vg.md. Log pbf/logs/pbfe.log. Stop: pbf/STOP_PBFE.
B=/home/project-b/LJW/agentbench2
W=$B/pbg/ana
cd $W || exit 1
source $B/ops/env_ab.sh
unset PB_STEP0_ONLY
export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
LANE=a5000; NS=8; NEED=22900; STALL=900
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
C=pbf
export PB_A=$W PB_DIR=$W/$C PB_SERVER=pb_serve_v4.py PB_NSEQ=$NS PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PB_PRENAME_MODE=precall PB_PRENAME_MAX=0
export AB_FORBIDDEN_GPUS=0,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
mkdir -p $C/runs $C/logs
LG=$W/$C/logs/pbfe.log
STOPF=$C/STOP_PBFE
say() { echo "$(date '+%F %T') pbfe gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
for x in tasks.json data scen; do [ -e $C/$x ] || ln -s ../pbc/$x $C/$x; done
[ -e $C/arms_s0vg.json ] || $HPY - <<'EOF'
import json
s = json.load(open("pbc/arms_s0vg.json"))
s["rule"] = ("full episodes (E20 design with a random arm), lane-a5000 screen tasks, the s0vg sets unchanged (pb/arms_s0vg.json), pre-call "
             "window at every model turn; " + s["rule"])
json.dump(s, open("pbf/arms_s0vg.json", "w"), ensure_ascii=False)
EOF
CT=$($HPY -c "import json;print(','.join(json.load(open('$C/arms_s0vg.json'))['cats']))")
left() {  # left OUT TF: screen tasks of fold TF on this lane without a clean row in runs/OUT.jsonl
  $HPY - $C/runs/$1.jsonl $C/tasks.json $2 $LANE <<'EOF'
import hashlib, json, os, sys
ok = set()
if os.path.exists(sys.argv[1]):
    for l in open(sys.argv[1], encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
md5 = lambda s: hashlib.md5(s.encode()).hexdigest()
T = [t for t in json.load(open(sys.argv[2]))["tasks"] if t["lane"] == sys.argv[4] and int(t["fold"]) == int(sys.argv[3])
     and int(md5(f"screen|{t['sid']}")[:8], 16) % 4 == 0]
print(sum(t["id"] not in ok for t in T))
EOF
}
nrows() { [ -e $C/runs/$1.jsonl ] && wc -l < $C/runs/$1.jsonl || echo 0; }
job() {  # job ARM SETFOLD TASKFOLD OUT
  local ARM=$1 SF=$2 TF=$3 OUT=$4 pass
  [ -e $C/runs/$OUT.DONE ] && return 0
  for pass in 1 2 3; do
    stop
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    until [ "$(free_mb $G)" -ge $NEED ]; do stop; sleep 20; done
    if ! bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; say "guard2 refused, wait 300 s"; sleep 300; continue
    fi
    export PB_MEM=$(awk -v n=$NEED -v t=$(tot_mb $G) 'BEGIN { x = (n - 300) / t; if (x > 0.92) x = 0.92; printf "%.3f", x }')
    say "start $OUT pass $pass (tasks left $(left $OUT $TF), free $(free_mb $G) MiB, PB_MEM $PB_MEM)"
    CUDA_VISIBLE_DEVICES=$G PB_PORT=$PORT PB_ARM=$ARM PB_ARMFILE=arms_s0vg.json PB_EDITPOS=prename PB_SETFOLD=$SF PB_TAG=full_$OUT \
      $VPY -u $PB_SERVER >> $C/logs/serve_$OUT.log 2>&1 &
    local SP=$! ok=0 i
    for i in $(seq 1 240); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }
      kill -0 $SP 2> /dev/null || break
      sleep 5
    done
    flock -u 8; exec 8>&-
    if [ $ok = 0 ]; then
      say "server not up: $OUT ($(grep -m1 -iE 'error|memory' $C/logs/serve_$OUT.log | cut -c1-200))"; kill $SP 2> /dev/null; wait $SP 2> /dev/null
      sleep 60; continue
    fi
    say "server up $OUT pid $SP"
    $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane $LANE --fold $TF --cats $CT --subset screen \
      --workers $NS >> $C/logs/run_$OUT.log 2>&1 &
    local RP=$! last=$(nrows $OUT) t0=$(date +%s)
    while kill -0 $RP 2> /dev/null; do
      sleep 60
      local n=$(nrows $OUT)
      if [ "$n" != "$last" ]; then last=$n; t0=$(date +%s); fi
      if [ $(( $(date +%s) - t0 )) -ge $STALL ]; then
        say "stall: $OUT gained no row for $STALL s at $n rows ($(grep -E 'throughput' $C/logs/serve_$OUT.log | tail -1 | cut -c1-160)); stop the pass"
        kill $RP 2> /dev/null; break
      fi
      [ -e $STOPF ] && { kill $RP 2> /dev/null; break; }
    done
    wait $RP 2> /dev/null
    local rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> $C/logs/serve_$OUT.log; echo >> $C/logs/serve_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    local lf=$(left $OUT $TF)
    say "$OUT pass $pass rc=$rc, rows $(nrows $OUT), fold-$TF tasks without a clean row: $lf"
    [ "$lf" = 0 ] && { touch $C/runs/$OUT.DONE; return 0; }
    sleep 30
  done
  say "$OUT: tasks left after 3 passes ($(left $OUT $TF)), kept as is"
  touch $C/runs/$OUT.DONE
}
gpu() {  # gpu G PORT TASKFOLD
  G=$1; PORT=$2; local TF=$3 SF=$((1 - $3))
  job H1024 $SF $TF s0vg_H1024_s${SF}_$LANE
  job rH1024 $SF $TF s0vg_rH1024_s${SF}_$LANE
  job base 0 $TF base_${LANE}_f$TF
  say "lane done (fold-$TF tasks)"
}
say "start: s0vg full episodes, lane-a5000 screen tasks, GPU 1 fold-0 tasks, GPU 2 fold-1 tasks"
gpu 1 18597 0 &
gpu 2 18598 1 &
wait
G=""
$HPY ab_pb.py report s0vg > /dev/null 2>> $LG
say "report: $(grep -E '^\| (base|H1024|rH1024) \|' $C/report_s0vg.md | head -3 | cut -c1-120 | tr '\n' ' ')"
say "report pooled: $(grep -E '^\| pooled' $C/report_s0vg.md | tail -1)"
say "PBFE_DONE"
