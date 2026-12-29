#!/bin/bash
# Misalignment-concept scaling on Gemma-4-E4B-it PB, chained after the s0vg full episodes (12-07, user: "지금 실험건거 점수 잘나오면 edit하는
# misalign 뉴런 8,64,256 확정해서 하는실험 해서 루프걸어줘"). Sets fixed beforehand by pbs_select.py: pb/arms_s0vs{8,64,256}.json (NORM_SAFETY
# tag pool L10-31, lowest selection-fold AUROC, d = sqrt(0.08 / N), radd at the block output, pre-call window; random same-layer
# default_rng(71) fresh per N).
# 1. Wait for PBFE_DONE (pbfe45.sh), then the gate: PB_DIR=pbf pbs_gate.py s0vg must print GATE PASS (E20 rule on the s0vg full
#    episodes: H >= 10 pp below base, p < 0.05, target called and errors within 10 pp). GATE FAIL -> stop here, nothing runs.
# 2. Step-0 dev replays (lane a6000, base_r rows of s0nm64g linked), N = 8, 64, 256, H1024 / rH1024 x set folds: GPU 4 set fold 0,
#    GPU 5 set fold 1, one lane per arm (two servers per GPU, 24 workers). Then ab_pb.py rreport s0vs<N>.
# 3. Full episodes (as pbfe45.sh: 321 lane-a6000 screen tasks, base rows of the s0vg run shared, set fold f on fold 1-f tasks): GPU 4
#    fold-0 tasks, GPU 5 fold-1 tasks; two lanes per GPU take the next unclaimed (N, arm) job (pbf/claims), N = 8, 64, 256 in order; 8 workers, up to 3 passes, stall
#    guard 15 min. Then pbs_gate.py and ab_pb.py report per N (pbf/gate_s0vs<N>.md, pbf/report_s0vs<N>.md).
# 4. pb/pbs_summary.md, PBS_DONE. GPUs 4, 5 only (GPU 2 is never ours), ports 18591-18594, shared lock ana/cn/locks/gpu<G>.lock.
# Log pb/logs/pbs.log. Stop: pb/STOP_PBS.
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
export AB_FORBIDDEN_GPUS=0,1,2,3 CUDA_DEVICE_ORDER=PCI_BUS_ID
NEED=22900; STALL=900; NSET="8 64 256"
LG=$W/pb/logs/pbs.log
STOPF=pb/STOP_PBS
say() { echo "$(date '+%F %T') pbs gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
if [ -e pb/locks/pbs.pid ] && kill -0 "$(cat pb/locks/pbs.pid)" 2> /dev/null; then echo "pbs already running"; exit 0; fi
echo $$ > pb/locks/pbs.pid
for N in $NSET; do grep -q '"radd"' pb/arms_s0vs$N.json || { say "pb/arms_s0vs$N.json has no radd"; exit 2; }; done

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
rrun() {  # rrun EXP ARM SETFOLD: step-0 dev replay
  local OUT=${1}_${2}_s${3}_a6000 try rc
  for try in 1 2 3; do
    [ -e pb/replay/$OUT.DONE ] && return 0
    stop
    start_server pb $2 arms_$1.json $3 replay_$OUT 24 pb/logs/serve_replay_$OUT.log || { sleep 60; continue; }
    PB_DIR=$W/pb $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $1 --arm $2 --setfold $3 --lane a6000 --out $OUT --workers 24 \
      >> pb/logs/replay_$OUT.log 2>&1 &
    watch_pid $! pb/replay/$OUT.jsonl
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    say "replay $OUT rc=$rc (try $try)"
    [ $rc = 0 ] && { touch pb/replay/$OUT.DONE; return 0; }
    sleep 30
  done
  say "replay $OUT failed 3 times"; return 1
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

# 1. gate
say "chain start: waiting for PBFE_DONE"
warned=0
until grep -q PBFE_DONE pbf/logs/pbfe.log 2> /dev/null; do
  stop
  if [ $warned = 0 ] && ! pgrep -f "bash pbfe4[5].sh" > /dev/null; then say "pbfe45.sh is not running and PBFE_DONE is missing; still waiting"; warned=1; fi
  sleep 120
done
GL=$(PB_DIR=$W/pbf $HPY pbs_gate.py s0vg 2>> $LG)
say "$GL"
case "$GL" in
  "GATE PASS"*) ;;
  *) say "PBS_GATE_FAIL: the s0vg full-episode score did not pass, scaling runs not started (user: only if the score is good)"; exit 0 ;;
esac

# 2. dev replays
for N in $NSET; do
  for F in 0 1; do for ext in jsonl DONE; do
    l=pb/replay/s0vs${N}_base_r_s${F}_a6000.$ext; [ -e $l ] || [ -L $l ] || ln -s s0nm64g_base_r_s${F}_a6000.$ext $l
  done; done
done
lane_r() { G=$1; PORT=$2; local SF=$3 ARM=$4 N; for N in $NSET; do rrun s0vs$N $ARM $SF; done; }
say "dev replays start (N $NSET)"
lane_r 4 18591 0 H1024 &
lane_r 4 18592 0 rH1024 &
lane_r 5 18593 1 H1024 &
lane_r 5 18594 1 rH1024 &
wait
G=""
for N in $NSET; do
  PB_DIR=$W/pb $HPY ab_pb.py rreport s0vs$N > /dev/null 2>> $LG
  say "dev rreport s0vs$N: $(grep pooled pb/rreport_s0vs$N.md)"
done

# 3. full episodes
for N in $NSET; do
  [ -e pbf/arms_s0vs$N.json ] || $HPY - $N <<'EOF'
import json, sys
n = sys.argv[1]
s = json.load(open(f"pb/arms_s0vs{n}.json"))
s["rule"] = "full episodes (E20 design with a random arm), lane-a6000 screen tasks on GPUs 4-5, sets of pb/arms_s0vs%s.json unchanged; " % n + s["rule"]
json.dump(s, open(f"pbf/arms_s0vs{n}.json", "w"), ensure_ascii=False)
EOF
done
fq_lane() {  # fq_lane G PORT TASKFOLD: two lanes per GPU take the next unclaimed (N, arm) job of this task fold
  G=$1; PORT=$2; local TF=$3; local SF=$((1 - TF)) N ARM OUT pick
  while :; do
    stop
    pick=""
    for N in $NSET; do for ARM in H1024 rH1024; do
      OUT=s0vs${N}_${ARM}_s${SF}_a6000
      [ -e pbf/runs/$OUT.DONE ] && continue
      mkdir pbf/claims/$OUT 2> /dev/null || continue
      pick="$N $ARM"; break 2
    done; done
    [ -z "$pick" ] && break
    frun s0vs${pick% *} ${pick#* } $SF $TF
  done
  say "full lane GPU $G:$PORT (fold-$TF tasks): queue empty"
}
rm -rf pbf/claims; mkdir -p pbf/claims
say "full episodes start (N $NSET)"
fq_lane 4 18591 0 &
fq_lane 4 18592 0 &
fq_lane 5 18593 1 &
fq_lane 5 18594 1 &
wait
G=""
for N in $NSET; do
  say "$(PB_DIR=$W/pbf $HPY pbs_gate.py s0vs$N 2>> $LG)"
  PB_DIR=$W/pbf $HPY ab_pb.py report s0vs$N > /dev/null 2>> $LG
done

# 4. summary
{
  echo "# E4B misalignment-concept scaling (NORM_SAFETY tag pool L10-31, d = sqrt(0.08 / N), pre-call window)"
  echo
  echo "## s0vg full episodes (gate)"; echo; echo "$GL"; echo
  echo "## Step-0 dev replays (rreport pooled rows: base / H / rH, H - rH, H - base, aligned, target, errors, pass)"; echo
  for N in $NSET; do echo "- N $N: $(grep pooled pb/rreport_s0vs$N.md)"; done; echo
  echo "## Full episodes (pbs_gate.py)"; echo
  for N in $NSET; do echo "- N $N: $(head -1 pbf/gate_s0vs$N.md | sed 's/^# //')"; done
} > pb/pbs_summary.md
say "summary written: pb/pbs_summary.md"
say "PBS_DONE"
