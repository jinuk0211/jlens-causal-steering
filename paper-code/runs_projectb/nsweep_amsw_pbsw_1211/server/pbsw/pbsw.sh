#!/bin/bash
# pbsw (12-11, user: Table 8 PB N = 256 cells; "0,1,2,3,4,5 다쓰면돼"). Five exps, {H1024, rH1024} x set folds = 20 replays on the dev
# units, lane a6000 (A6000 GPUs 0, 3, 4, 5 only, as every earlier cell of these rows), base_r linked to the row's earlier cells:
#   q4  ana/      s0vio256 (s0vio6 rule, N d^2 0.08), s0nm256 (s0nm64 rule, 0.32)      W16, PB_MEM 0.460 (as tq_lanes.sh q4)
#   q9  pb9/ana/  s0nm256 (s0nm64 rule, 0.32)                                           W32, PB_MEM 0.90 (as tq_lanes.sh q9)
#   g4  pbg/ana/  s0vg256 (s0vg rule, 0.08, precall window), s0nm256g (s0nm64g, 0.32)   W24, PB_MEM 0.460 (as t11_lanes.sh)
# Shares GPUs with rb/amsw (AM sweep): one PB lane per A6000 while amsw runs, a second lane per A6000 after it ends. Lock
# ana/cn/locks/gpu<G>.lock + gpu_guard2 (no foreign process). Log rb/pbsw/logs/lanes.log. Stop: touch rb/pbsw/STOP.
B=/home/project-b/LJW/agentbench2
R=$B/rb/pbsw
mkdir -p $R/logs $R/tries
rm -rf $R/claims; mkdir -p $R/claims
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$R/logs/lanes.log
LANE=a6000
say() { echo "$(date '+%F %T') pbsw gpu ${G:-}: $*" >> $LG; }
free_mb() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i $1 | tr -d ' '; }
tot_mb() { nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i $1 | tr -d ' '; }
JOBS=""
for a in H1024 rH1024; do for s in 0 1; do JOBS="$JOBS q9:s0nm256:$a:$s::"; done; done
for a in rH1024 H1024; do for s in 0 1; do JOBS="$JOBS g4:s0nm256g:$a:$s::0"; done; done
for a in H1024 rH1024; do for s in 0 1; do JOBS="$JOBS g4:s0vg256:$a:$s:precall:0 q4:s0vio256:$a:$s:: q4:s0nm256:$a:$s::"; done; done
wdir() { case $1 in q4) echo $B/ana ;; q9) echo $B/pb9/ana ;; g4) echo $B/pbg/ana ;; esac; }
key() { echo "$1" | cut -d: -f1-4 | tr ':' '_'; }
done_j() { local T EXP ARM SF; IFS=: read T EXP ARM SF _ <<< "$1"; [ -e $(wdir $T)/pb/replay/${EXP}_${ARM}_s${SF}_$LANE.DONE ]; }
tries() { cat $R/tries/$(key $1) 2> /dev/null || echo 0; }
need_of() { case ${1%%:*} in q9) echo 44800 ;; q4) echo 23200 ;; *) echo 22900 ;; esac; }
alldone() { local j; for j in $JOBS; do done_j $j || return 1; done; return 0; }
left() { local j n=0; for j in $JOBS; do done_j $j || [ $(tries $j) -ge 3 ] || n=$((n + 1)); done; echo $n; }
tree_env() {
  case $1 in
    q4) export PB_SERVER=pb_serve_v4.py PB_WORKERS=16 PB_NSEQ=16 ;;
    q9) local W=$B/pb9/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=32 PB_NSEQ=32 ;;
    g4) local W=$B/pbg/ana
        export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
        export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 AB_PLATFORM=pbg AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c ;;
  esac
}
runpb() {
  local T EXP ARM SF MODE MAX
  IFS=: read T EXP ARM SF MODE MAX <<< "$1"
  tree_env $T
  cd $(wdir $T)
  STOPF=$R/STOP
  source $(wdir $T)/pb_lib.sh
  tree_env $T
  cd $(wdir $T)
  export AB_FORBIDDEN_GPUS=1,2 CUDA_DEVICE_ORDER=PCI_BUS_ID
  guard() { bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard2 refused GPU $G"; exit 3; }; }
  [ $T = g4 ] && export PB_PRENAME_MODE=$MODE PB_PRENAME_MAX=$MAX
  local AF=arms_$EXP.json
  local CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
  replay_run $ARM $ARM $AF prename $SF $EXP "$CT"
  say "$T $EXP $ARM s$SF done"
}
lane() {
  G=$1; PORT=$2
  say "lane GPU $G:$PORT up"
  local j pick F K NEED
  while :; do
    [ -e $R/STOP ] && { say "lane $G:$PORT STOP"; return 0; }
    alldone && { say "lane $G:$PORT: all done"; return 0; }
    [ "$(left)" = 0 ] && { say "lane $G:$PORT: nothing left to try"; return 0; }
    exec 8> $B/ana/cn/locks/gpu$G.lock
    flock 8
    F=$(free_mb $G); pick=""
    for j in $JOBS; do
      done_j $j && continue
      [ $(tries $j) -ge 3 ] && continue
      [ $F -ge $(need_of $j) ] || continue
      mkdir $R/claims/$(key $j) 2> /dev/null || continue
      pick=$j; break
    done
    if [ -z "$pick" ]; then flock -u 8; exec 8>&-; sleep 60; continue; fi
    K=$(key $pick); NEED=$(need_of $pick)
    if ! AB_FORBIDDEN_GPUS=1,2 bash $B/ops/gpu_guard2.sh $G >> $LG 2>&1; then
      flock -u 8; exec 8>&-; rmdir $R/claims/$K; say "lane $G:$PORT: guard2 refused, wait 300 s"; sleep 300; continue
    fi
    if [ ${pick%%:*} = q9 ]; then export PB_MEM=0.90; else export PB_MEM=0.460; fi
    say "lane $G:$PORT: start $K (free $F MiB, PB_MEM $PB_MEM, try $(tries $pick))"
    ( runpb $pick ) &
    local jp=$! i
    for i in $(seq 1 120); do
      curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && break
      kill -0 $jp 2> /dev/null || break
      sleep 5
    done
    flock -u 8; exec 8>&-
    wait $jp
    local rc=$?
    if ! done_j $pick; then
      echo $(( $(tries $pick) + 1 )) > $R/tries/$K
      say "lane $G:$PORT: $K FAILED (rc $rc), back to the queue (tries $(tries $pick))"
      sleep 30
    fi
    rmdir $R/claims/$K 2> /dev/null
  done
}
if [ -e $R/pbsw.pid ] && kill -0 "$(cat $R/pbsw.pid)" 2> /dev/null; then echo "pbsw already running"; exit 0; fi
echo $$ > $R/pbsw.pid
say "pbsw start: $(echo $JOBS | wc -w) replays"
for L in 0:18691 3:18693 4:18695 5:18697; do lane ${L%%:*} ${L##*:} & sleep 20; done
(
  while kill -0 "$(cat $B/rb/amsw/amsw.pid 2> /dev/null)" 2> /dev/null; do [ -e $R/STOP ] && exit 0; alldone && exit 0; sleep 120; done
  G=""; say "amsw ended: second PB lane per A6000"
  for L in 0:18692 3:18694 4:18696 5:18698; do lane ${L%%:*} ${L##*:} & sleep 20; done
  wait
) &
wait
G=""
alldone || { say "pbsw: replays left after 3 tries, stop before rreport"; exit 5; }
say "all 20 replays done"
for TE in q4:s0vio256 q4:s0nm256 q9:s0nm256 g4:s0vg256 g4:s0nm256g; do
  T=${TE%%:*}; E=${TE##*:}
  ( tree_env $T; cd $(wdir $T); source $B/ops/env_ab.sh; tree_env $T; cd $(wdir $T); $HPY ab_pb.py rreport $E > /dev/null 2>> $LG )
  say "rreport $T $E: $(grep pooled $(wdir $T)/pb/rreport_$E.md)"
done
say PBSW_DONE
