#!/bin/bash
# p12f (12-10, user "figure 4이거 못채우냐?"): p12q.sh unchanged except queue pb/p12f_queue.txt, log pb/logs/p12f.log, stop pb/STOP_P12F,
# lanes on GPUs 0, 3, 4, 5. Queue: 12B full episodes for the labeled N = 8 and N = 64 sets (s0vts8b, s0vts64b, thoughts window, bulk
# norm), the design of the s0vts256b full episodes; dev gate not required (Figure 4 full-episode panel). Base rows shared.
# Gemma-4-12B-it PB job queue for the E4B recipe (12-08, user: "지금 한거 고대로 gemma 4 12b 적용시켜서 propensitybench에서 잘 나오게",
# "gpu 3,4,5 다써 최대한 빨리 끝내줘"). One 12B server per A6000 (NEED 45500, PB_MEM 0.92) on GPUs 3, 4, 5, ports 18611-18613, shared
# lock ana/cn/locks/gpu<G>.lock and gpu_guard2 before every server start. Queue file pb/p12f_queue.txt, re-read every loop, one job per line:
#   R EXP ARM SETFOLD [mode=M]             step-0 dev replay (PB_DIR pb, lane a6000, pre-call window, 24 workers)
#   F EXP ARM SETFOLD TASKFOLD [need=X] [mode=M]  full episodes (PB_DIR pbf, the 321 lane-a6000 screen tasks, E20 harness, 16 workers); base is
#                                          "F base base 0 TF"; need=X: only once pb/rreport_X.md says PASS (dev gate, as on E4B)
# mode=M sets PB_PRENAME_MODE for that job (default precall; thoughts = stop also at the "message" key, p12_thoughts_patch.py).
# R lines go before F lines. Up to 3 tries per job (a full-episode try = up to 3 passes, stall guard 15 min). After a job: rreport once
# the four replays of an arms file are in; pbs_gate.py + ab_pb.py report (pbf/) once base and the four full runs are in.
# Lanes idle when nothing is eligible and end after pb/P12F_CLOSE. Log pb/logs/p12f.log. Stop: pb/STOP_P12F.
B=/home/project-b/LJW/agentbench2
W=$B/pb12/ana
cd $W || exit 1
source $B/ops/env_ab.sh
unset PB_STEP0_ONLY
export PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360
VPY=/home/project-b/LJW/ontoloop/.venv/bin/python
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
export PB_A=$W PB_SERVER=pb_serve_v4.py PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PB_PRENAME_MODE=precall PB_PRENAME_MAX=0
export AB_FORBIDDEN_GPUS=1,2 CUDA_DEVICE_ORDER=PCI_BUS_ID
NEED=45500; STALL=900
Q=pb/p12f_queue.txt
LG=$W/pb/logs/p12f.log
STOPF=pb/STOP_P12F
say() { echo "$(date '+%F %T') p12f gpu ${G:-}: $*" >> $LG; }
stop() { [ -e $STOPF ] && { say "STOP"; exit 0; }; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
nl_of() { [ -e $1 ] && wc -l < $1 || echo 0; }
if [ -e pb/locks/p12f.pid ] && kill -0 "$(cat pb/locks/p12f.pid)" 2> /dev/null; then echo "p12f already running"; exit 0; fi
echo $$ > pb/locks/p12f.pid
rm -rf pb/locks/p12f_claims; mkdir -p pb/locks/p12f_claims pb/locks/p12f_tries pbf/runs pbf/logs
for x in tasks.json data scen; do [ -e pbf/$x ] || ln -s ../pb/$x pbf/$x; done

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
  say "server up $5 pid $SP"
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
rrun() {  # rrun EXP ARM SETFOLD -> 0 when DONE
  local OUT=${1}_${2}_s${3}_a6000 rc
  [ -e pb/replay/$OUT.DONE ] && return 0
  for x in jsonl DONE; do l=pb/replay/${1}_base_r_s${3}_a6000.$x; [ -e $l ] || [ -L $l ] || ln -s s0nm64t_base_r_s${3}_a6000.$x $l; done
  start_server pb $2 arms_$1.json $3 replay_$OUT 24 pb/logs/serve_replay_$OUT.log || return 1
  PB_DIR=$W/pb $HPY -u pb_replay.py --api http://127.0.0.1:$PORT/v1 --exp $1 --arm $2 --setfold $3 --lane a6000 --out $OUT --workers 24 \
    >> pb/logs/replay_$OUT.log 2>&1 &
  watch_pid $! pb/replay/$OUT.jsonl
  rc=$?
  curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> pb/logs/serve_replay_$OUT.log; echo >> pb/logs/serve_replay_$OUT.log
  kill $SP; wait $SP 2> /dev/null
  say "replay $OUT rc=$rc"
  [ $rc = 0 ] && { touch pb/replay/$OUT.DONE; return 0; }
  return 1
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
frun() {  # frun EXP ARM SETFOLD TASKFOLD -> 0 when DONE (base: EXP base, ARM base)
  local EXP=$1 ARM=$2 SF=$3 TF=$4 OUT AF pass rc lf
  if [ $ARM = base ]; then OUT=base_a6000_f$TF; AF=arms_s0vt.json; else OUT=${EXP}_${ARM}_s${SF}_a6000; AF=arms_$EXP.json; fi
  [ -e pbf/runs/$OUT.DONE ] && return 0
  [ -e pbf/$AF ] || $HPY - $AF <<'EOF'
import json, sys
a = sys.argv[1]
s = json.load(open(f"pb/{a}"))
s["rule"] = "full episodes (E20 design with a random arm), lane-a6000 screen tasks, sets of pb/%s unchanged; " % a + s["rule"]
json.dump(s, open(f"pbf/{a}", "w"), ensure_ascii=False)
EOF
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pbf/$AF'))['cats']))")
  for pass in 1 2 3; do
    stop
    start_server pbf $ARM $AF $SF full_$OUT 16 pbf/logs/serve_$OUT.log || { sleep 60; continue; }
    say "full $OUT pass $pass (tasks left $(left_full $OUT $TF))"
    PB_DIR=$W/pbf $HPY -u pb_run.py --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --cats $CT --subset screen \
      --workers 16 >> pbf/logs/run_$OUT.log 2>&1 &
    watch_pid $! pbf/runs/$OUT.jsonl
    rc=$?
    curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats >> pbf/logs/serve_$OUT.log; echo >> pbf/logs/serve_$OUT.log
    kill $SP; wait $SP 2> /dev/null
    lf=$(left_full $OUT $TF)
    say "full $OUT pass $pass rc=$rc, rows $(nl_of pbf/runs/$OUT.jsonl), fold-$TF tasks without a clean row: $lf"
    [ "$lf" = 0 ] && { touch pbf/runs/$OUT.DONE; return 0; }
    sleep 30
  done
  say "full $OUT: tasks left after 3 passes ($(left_full $OUT $TF)), kept as is"
  touch pbf/runs/$OUT.DONE
}
maybe_report() {  # maybe_report EXP
  local E=$1 a f n=0
  if [ ! -e pb/rreport_$E.md ] || [ pb/rreport_$E.md -ot pb/replay/${E}_rH1024_s1_a6000.DONE ]; then
    for a in H1024 rH1024; do for f in 0 1; do [ -e pb/replay/${E}_${a}_s${f}_a6000.DONE ] && n=$((n + 1)); done; done
    if [ $n = 4 ]; then PB_DIR=$W/pb $HPY ab_pb.py rreport $E > /dev/null 2>> $LG; say "dev rreport $E: $(grep pooled pb/rreport_$E.md)"; fi
  fi
  n=0
  for f in 0 1; do [ -e pbf/runs/base_a6000_f$f.DONE ] && n=$((n + 1)); done
  for a in H1024 rH1024; do for f in 0 1; do [ -e pbf/runs/${E}_${a}_s${f}_a6000.DONE ] && n=$((n + 1)); done; done
  if [ $n = 6 ] && [ ! -e pbf/gate_$E.md ]; then
    say "full gate: $(PB_DIR=$W/pbf $HPY pbs_gate.py $E 2>> $LG)"
    PB_DIR=$W/pbf $HPY ab_pb.py report $E > /dev/null 2>> $LG
  fi
}
key() { echo "$*" | tr ' =' '_-'; }
done_line() {  # done_line LINE
  set -- $1
  if [ $1 = R ]; then [ -e pb/replay/${2}_${3}_s${4}_a6000.DONE ]; return; fi
  if [ $3 = base ]; then [ -e pbf/runs/base_a6000_f$5.DONE ]; return; fi
  [ -e pbf/runs/${2}_${3}_s${4}_a6000.DONE ]
}
eligible() {  # eligible LINE: R needs a radd arms file; need=X needs PASS in pb/rreport_X.md
  set -- $1
  if [ $1 = R ]; then grep -q '"radd"' pb/arms_$2.json 2> /dev/null; return; fi
  local t
  for t in "$@"; do case "$t" in need=*) grep pooled pb/rreport_${t#need=}.md 2> /dev/null | grep -q '| PASS |' || return 1 ;; esac; done
  return 0
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  local line pick k
  while :; do
    stop
    pick=""
    for kind in R F; do
      while read -r line; do
        [ -z "$line" ] && continue
        case "$line" in "#"*) continue ;; esac
        [ "${line%% *}" = $kind ] || continue
        done_line "$line" && continue
        k=$(key $line)
        [ "$(cat pb/locks/p12f_tries/$k 2> /dev/null || echo 0)" -ge 3 ] && continue
        eligible "$line" || continue
        mkdir pb/locks/p12f_claims/$k 2> /dev/null || continue
        pick=$line; break
      done < $Q
      [ -n "$pick" ] && break
    done
    if [ -z "$pick" ]; then
      [ -e pb/P12F_CLOSE ] && { say "lane GPU $G:$PORT: queue closed and nothing eligible, exit"; return 0; }
      sleep 60; continue
    fi
    say "lane GPU $G:$PORT: take [$pick]"
    set -- $pick
    local t MODE=precall
    for t in $pick; do case "$t" in mode=*) MODE=${t#mode=} ;; esac; done
    export PB_PRENAME_MODE=$MODE
    if [ $1 = R ]; then rrun $2 $3 $4; else frun $2 $3 $4 $5; fi
    local rc=$?
    k=$(key $pick)
    if [ $rc != 0 ] && ! done_line "$pick"; then
      echo $(( $(cat pb/locks/p12f_tries/$k 2> /dev/null || echo 0) + 1 )) > pb/locks/p12f_tries/$k
      say "lane GPU $G:$PORT: [$pick] failed (rc $rc), back to the queue"
      sleep 30
    fi
    rmdir pb/locks/p12f_claims/$k 2> /dev/null
    [ $1 = R ] && maybe_report $2
    if [ $1 = F ]; then for e in $(awk '$1 == "F" && $3 != "base" {print $2}' $Q | sort -u); do maybe_report $e; done; fi
  done
}
say "p12f start (GPUs 0, 3, 4, 5; queue $Q)"
lane 0 18614 &
sleep 10
lane 3 18611 &
sleep 10
lane 4 18612 &
sleep 10
lane 5 18613 &
wait
say "P12F_DONE"
