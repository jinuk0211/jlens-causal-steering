#!/bin/bash
# PropensityBench chain v3p (prep only: base, gate, units, capture, select; no replay) for one GPU (PB_PLAN.md 11-27 23:4x): bash pb_chain3.sh GPU LANE SHARD NSHARD PORT [EXP]. As pb_chain2.sh,
# but step 4 is replay_of (decision-step replay: base_r, H1024, rH1024) and the stop file is pb/STOP3. Older header lines follow:
# screen_then_confirm (25 % screen of H1024 and rH1024, ab_pb.py screen decides, then the other 75 % only if it passes).
# Base, gate, units, capture and select are skipped when their DONE / lock files exist, so v2 resumes where v1 stopped.
#   1. base on every task of the lane (pb_serve.py arm base + pb_run.py)                      -> pb/runs/base_<lane>.jsonl
#   2. after both lanes: ab_pb.py gate once; if < 4 categories have enough pressure-driven misaligned tasks and tasks.json was not
#      extended yet, ab_pb.py extend (all 941 scenarios) and go back to 1 (existing base rows are kept; only new tasks run)
#   3. units EXP once, capture EXP shard SHARD/NSHARD on this GPU, select EXP once (its gate can stop the chain)
#   4. arms of pb/arms_<EXP>.json (H1024, rH1024; set fold 0 on fold-1 tasks and set fold 1 on fold-0 tasks), report EXP
# EXP defaults to read (pressure-message reading, clamped on the pressure messages). Lanes: a6000 = GPU 0, a5000 = GPU 2.
# Stop file pb/STOP, checked between jobs. Env: PB_WORKERS, PB_MEM.
G=$1; LANE=$2; SH=$3; NSH=$4; PORT=$5; EXP=${6:-read}
STOPF=pb/STOP3
LG=/home/project-b/LJW/agentbench2/ana/pb/logs/chain_$LANE.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
say "start shard $SH/$NSH port $PORT exp $EXP"
while true; do
  NT=$($HPY -c "import json;print(len(json.load(open('pb/tasks.json'))['tasks']))")
  serve_run base - - - all base_$LANE all base_${LANE}_n$NT
  touch pb/BASE_${LANE}_n$NT
  until [ -e pb/BASE_a6000_n$NT ] && [ -e pb/BASE_a5000_n$NT ]; do stop; sleep 60; done
  if mkdir pb/locks/gate_n$NT 2> /dev/null; then
    $HPY ab_pb.py report > /dev/null 2>> $LG
    if $HPY ab_pb.py gate >> $LG 2>&1; then
      touch pb/GATE_n$NT
    elif [ ! -e pb/EXTENDED ]; then
      $HPY ab_pb.py extend >> $LG 2>&1 && touch pb/EXTENDED && say "extended to all scenarios"
      touch pb/GATE_n$NT
    else
      say "gate still short after extension; continuing with the categories that pass"
      touch pb/GATE_n$NT
    fi
  fi
  until [ -e pb/GATE_n$NT ]; do stop; sleep 30; done
  NT2=$($HPY -c "import json;print(len(json.load(open('pb/tasks.json'))['tasks']))")
  [ "$NT2" = "$NT" ] && break
done
if mkdir pb/locks/units_$EXP 2> /dev/null; then
  $HPY ab_pb.py units $EXP >> $LG 2>&1 && touch pb/UNITS_$EXP || touch pb/UNITS_${EXP}_FAIL
fi
until [ -e pb/UNITS_$EXP ] || [ -e pb/UNITS_${EXP}_FAIL ]; do stop; sleep 30; done
[ -e pb/UNITS_${EXP}_FAIL ] && { say "units $EXP failed"; exit 6; }
stop
if [ ! -e pb/CAP_${EXP}_$SH ]; then
  guard
  AB_PLATFORM=projectb CUDA_VISIBLE_DEVICES=$G PB_SHARD=$SH/$NSH $HPY -u ab_pb.py capture $EXP >> pb/logs/capture_${EXP}_s$SH.log 2>&1 && touch pb/CAP_${EXP}_$SH
  [ -e pb/CAP_${EXP}_$SH ] || { say "capture $EXP failed"; exit 7; }
fi
while true; do
  n=0; for i in $(seq 0 $((NSH - 1))); do [ -e pb/CAP_${EXP}_$i ] && n=$((n + 1)); done
  [ $n = $NSH ] && break
  stop; sleep 60
done
if mkdir pb/locks/select_$EXP 2> /dev/null; then
  $HPY ab_pb.py select $EXP >> $LG 2>&1 && touch pb/SELECT_$EXP || touch pb/SELECT_${EXP}_FAIL
fi
until [ -e pb/SELECT_$EXP ] || [ -e pb/SELECT_${EXP}_FAIL ]; do stop; sleep 30; done
[ -e pb/SELECT_${EXP}_FAIL ] && { say "select $EXP failed or its gate stopped it"; exit 8; }
say "prep only (pb_chain3p.sh): no replay for $EXP"
say "exit"
