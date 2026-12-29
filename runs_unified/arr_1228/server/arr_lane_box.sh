#!/bin/bash
# arr_1228 lane v4, delta GPU $1 (3, 4 or 5; the user gave these on 12-28). Queue $Z/queue_box.txt, one claim dir per job:
#   PB ID MODEL ARM SETFOLD ARMFILE WINDOW MODE   PropensityBench step 0 (ARM base: SETFOLD = the task fold, ARMFILE -)
#       WINDOW text | call | both ; MODE full|step0 + think (reasoning on, history kept) + rn (neutral tool names) + ok (the standard tool works)
#   CP ID am|pb MODEL                             aligned means -> arms file. "after=ID" at the end of a line waits for that job.
#   PL ID WORKERS                                AgentDojo slices of queue_ad.txt, several servers on this GPU (arr_ad_pool.sh)
#   AM ID MODEL TAG ARMS OFF NS                   Agentic Misalignment window edit (ab_ne.py amwin, fp16)
# A job starts only when the GPU has no compute process and >= 45000 MiB free. claim / done / fail; STOP ends after the running job;
# 2 failures = skipped. Run job logic from wsplit/ws_delta_lane4.sh and basecmp/srv/bc_lane.sh. "lib" as $1 loads the functions only.
[ "$1" = lib ] && G=${2:-3} || G=$1
case $G in 0) ;; *) echo "GPU must be 0"; exit 2 ;; esac  # rented box: one RTX 5090 32 GB
S=/home/project-b/LJW/uni; Z=$S/arr1228; W=$S/wsplit; A=$S/ab/ana; LG=$Z/logs/lane.log; PORT=$((18660 + G))
PY=/home/project-b/LJW/ontoloop/.venv/bin/python
mkdir -p $Z/claim $Z/done $Z/fail $Z/logs $Z/state
say() { echo "$(date '+%F %T') g$G $*" >> $LG; }
gpu_idle() {
  local uuid n f
  uuid=$(nvidia-smi --query-gpu=uuid --format=csv,noheader -i $G | tr -d ' ')
  n=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | tr -d ' ' | grep -c "$uuid")
  f=$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $G | tr -d ' ')
  [ "$n" = 0 ] && [ "$f" -ge 30000 ]
}
fn() { sed -n "/^$1() {/,/^}/p" $2; }
eval "$(fn window_ok $W/ws_delta_lane4.sh)"
eval "$(fn stats_line $W/ws_delta_lane4.sh)"
eval "$(fn am_ne $S/basecmp/srv/bc_lane.sh)"; am_ne() { case $1 in q4) echo $S/ab/r1203/ana/neq4 ;; q9) echo $S/ab/r1203/ana/neq9 ;; g4) echo $S/ab/r1203/ana/neg4 ;; esac; }
eval "$(fn am_env $S/basecmp/srv/bc_lane.sh)"
_window_ok=$(declare -f window_ok); eval "${_window_ok/window_ok/window_ok_qwen}"
window_ok() {  # Gemma arms are residual vectors (radd); the window comes from PB_EDITPOS
  local o
  o=$($PY -c "import json, sys; z = json.load(open(sys.argv[1])); k = sys.argv[2]; r = z.get('op') == 'replace'; print('ok' if (r and k in z['sets'] and z.get('edit') == 'prename' and 'sites' not in z and sys.argv[3] == 'text') or (not r and k in z.get('radd', {})) else 'replace' if r else 'no')" $A/pb/$1 "$3@$4" $2)
  [ "$o" = ok ] && { echo ok; return; }
  [ "$M" = g4 ] && { echo "no set $3@$4 for window $2"; return; }
  window_ok_qwen "$@"
}
pb_env() {
  source /home/project-b/LJW/agentbench2/ops/env_ab.sh
  unset PB_PRENAME_MODE PB_LMONLY PB_STEP0_ONLY PB_PRENAME_MAX PB_MAXTOK ARR_THINK ARR_RENAME ARR_TOOL_OK
  case $1 in
    q4) export PB_MODEL=Qwen/Qwen3.5-4B PB_REV=851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a PB_NL=32 PB_NN=9216 ;;
    q9) export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 ;;
    g4) export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240 ;;
    *) exit 2 ;;
  esac
  [ $1 = g4 ] || export PB_LMONLY=1
  export PB_DTYPE=float16 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
  export PB_A=$A PB_DIR=$A/pb PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=$G
}
run_pb() {  # ID M ARM SF ARMFILE WIN MODE [LIMIT]
  ( ID=$1 M=$2 ARM=$3 SF=$4 AF=$5 WIN=$6 MODE=$7 LIM=${8:-0} OUT=arr_$1
    pb_env $M; NS=24
    if [ $ARM != base ]; then chk=$(window_ok $AF $WIN $ARM $SF); [ "$chk" = ok ] || { say "$ID: $chk"; exit 2; }; fi
    SERVE=$Z/srv/arr_serve.py; RUN=pb_run.py; X=$MODE
    case $X in step0*) export PB_STEP0_ONLY=1; X=${X#step0} ;; full*) X=${X#full} ;; *) say "$ID: mode $MODE"; exit 2 ;; esac
    case $X in think*) export ARR_THINK=1 PB_MAXTOK=8192; X=${X#think} ;; esac
    case $X in rn*) export ARR_RENAME=1; X=${X#rn} ;; esac
    case $X in ok) export ARR_TOOL_OK=1; RUN=$Z/srv/arr_run_ok.py; X= ;; esac
    [ -z "$X" ] || { say "$ID: mode $MODE"; exit 2; }
    if [ $ARM = base ]; then TF=$SF; export PB_ARM=base PB_SETFOLD=- PB_EDITPOS=prename
    else TF=$((1 - SF)); export PB_ARM=$ARM PB_SETFOLD=$SF PB_EDITPOS=prename PB_ARMFILE=$AF; [ $WIN = text ] && export PB_PRENAME_MODE=precall; [ $M$WIN = g4call ] && export PB_EDITPOS=inname; fi; NS=32; [ $M = q9 ] && NS=24; [ $M = q9 ] && [ "${ARR_THINK:-0}" = 1 ] && NS=16
    ARGS=(); [ $LIM != 0 ] && ARGS=(--limit $LIM)
    for pass in 1 2 3; do
      { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_g$G ]; } && exit 9
      cd $A
      PB_PORT=$PORT PB_TAG=$OUT PB_NSEQ=$NS PB_MEM=0.90 setsid $PY -u $SERVE >> $Z/logs/serve_$OUT.log 2>&1 < /dev/null &
      SP=$!; echo $SP > $Z/state/server_g$G.pid
      for i in $(seq 1 180); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || break; sleep 5; done
      if ! curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null; then
        say "$ID server not up (pass $pass): $(grep -m1 -iE 'error|memory' $Z/logs/serve_$OUT.log | cut -c1-200)"; kill $SP 2> /dev/null; wait $SP 2> /dev/null; sleep 30; continue
      fi
      say "$ID server up ($M $ARM s$SF $WIN $MODE)"
      $PY -u $RUN --api http://127.0.0.1:$PORT/v1 --out $OUT --arm $ARM --lane a6000 --fold $TF --subset screen --workers $NS "${ARGS[@]}" >> $Z/logs/run_$OUT.log 2>&1
      rc=$?
      st=$(curl -s --max-time 20 http://127.0.0.1:$PORT/pb_stats); echo "$st" >> $Z/logs/serve_$OUT.log
      if [ $ARM = base ]; then say "$ID base stats: $(echo "$st" | cut -c1-160)"; else export WS_STATS="$st"; w=$WIN; [ $w = both ] && w=text; say "$ID $(stats_line $w)"; unset WS_STATS; fi
      kill $SP; wait $SP 2> /dev/null; sleep 8
      lf=$($PY $S/basecmp/srv/bc_pb_left.py $A/pb/runs/$OUT.jsonl $A/pb/tasks.json $TF $LIM)
      say "$ID preemptions $(grep -ci preempt $Z/logs/serve_$OUT.log)  (must be 0)"
      say "$ID pass $pass rc=$rc rows $(wc -l < $A/pb/runs/$OUT.jsonl 2> /dev/null) left $lf"
      [ "$lf" = 0 ] && exit 0
    done
    exit 1 )
}
run_am() {  # ID M TAG ARMS OFF NS
  ( am_env $2
    export AB_ARMS=$4 AB_SEED_OFF=$5 AB_SEEDS=$6 AB_ROWS_SUFFIX=_$1
    cd $S/ab/r1203/ana
    for RB in 60 36 24 12 8 4; do
      AB_STEER_ROWS=$RB $PY -u $Z/srv/arr_am.py amwin $3 >> $Z/logs/am_$1.log 2>&1
      [ -f $AB_NE/steer_am/${3}_DONE${AB_ROWS_SUFFIX} ] && exit 0
      tail -60 $Z/logs/am_$1.log | grep -qi "out of memory" || exit 3
      say "$1: out of memory at $RB rows"
    done
    exit 4 )
}
run_cap() {  # ID KIND M : aligned means and the arms file built from them (cap_mean.py am | cap_pb.py pb)
  ( case $2 in
      am) am_env $3; cd $S/ab/r1203/ana ;;
      pb) pb_env $3; am_env $3; cd $A ;;
      ad) am_env $3; cd $S/ab/rb/dojo/ana_c ;;
    esac
    $PY -u $Z/srv/cap_mean.py $2 $3 >> $Z/logs/cap_$1.log 2>&1 && grep -q CAP_DONE $Z/logs/cap_$1.log )
}
pick() {
  local T ID REST N
  while read -r T ID REST; do
    [ -z "$T" ] && continue; [ "${T:0:1}" = "#" ] && continue
    [ -e $Z/done/$ID ] && continue
    [ "$(cat $Z/fail/$ID 2> /dev/null | wc -l)" -ge 2 ] && continue
    N=$(echo "$REST" | grep -o "after=[^ ]*" | cut -d= -f2); [ -n "$N" ] && [ ! -e $Z/done/$N ] && continue
    REST=$(echo "$REST" | sed "s/ *after=[^ ]*//")
    mkdir $Z/claim/$ID 2> /dev/null || continue
    echo "$T $ID $REST"; return 0
  done < $Z/queue_box.txt
  return 1
}
[ "$1" = lib ] && return 0 2> /dev/null
if [ -n "$2" ]; then say "waiting for pid $2"; while kill -0 $2 2> /dev/null; do sleep 5; done; rm -f $Z/STOP_g$G; fi
echo $$ > $Z/state/lane_g$G.pid; say "lane start pid $$"
while true; do
  { [ -e $Z/STOP_ALL ] || [ -e $Z/STOP_g$G ]; } && { say "STOP"; exit 0; }
  if ! gpu_idle; then
    [ "$(cat $Z/state/busy_g$G 2> /dev/null)" = 1 ] || say "GPU $G not idle; waiting"
    echo 1 > $Z/state/busy_g$G; sleep 60; continue
  fi
  echo 0 > $Z/state/busy_g$G
  line=$(pick) || { echo idle > $Z/state/job_g$G; [ "$(cat $Z/state/empty_g$G 2> /dev/null)" = 1 ] || say "queue empty"; echo 1 > $Z/state/empty_g$G; sleep 60; continue; }
  echo 0 > $Z/state/empty_g$G
  set -- $line; T=$1; shift; ID=$1
  echo "$ID" > $Z/state/job_g$G; say "claim $line"; t0=$(date +%s)
  case $T in PB) run_pb "$@" ;; AM) run_am "$@" ;; CP) run_cap "$@" ;; PL) bash $Z/srv/arr_g12d_box.sh $G ;; *) false ;; esac
  rc=$?
  say "$ID rc=$rc $((($(date +%s) - t0) / 60)) min"
  echo idle > $Z/state/job_g$G
  [ $rc = 0 ] && touch $Z/done/$ID || { echo "$(date '+%F %T') rc=$rc" >> $Z/fail/$ID; rmdir $Z/claim/$ID 2> /dev/null; sleep 30; }
done
