#!/bin/bash
# rreport + per-fold breakdown for the post-hoc ablations whose six replays are DONE. bash abl_report.sh
B=/home/project-b/LJW/agentbench2
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
rep() {  # rep MODEL DIR EXP LANE
  local W
  if [ $1 = 9 ]; then W=$B/pb9/ana; export PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
  else W=$B/pbg/ana; export PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240; fi
  cd $W
  local n=$(ls $2/replay/$3_*_$4.DONE 2> /dev/null | wc -l)
  [ $n -ge 6 ] || { echo "$1 $2 $3: $n/6 DONE"; return; }
  PB_A=$W PB_DIR=$W/$2 $HPY ab_pb.py rreport $3 > /dev/null 2>&1
  echo "== $1 $2 $3 ($4 tasks): $(grep pooled $2/rreport_$3.md)"
  python3 pb_rbreak.py $2 $3 $4 2>&1 | grep -E "^(base_r|H1024|rH1024) " | grep " mis "
}
rep 9 pb s0nm64r72 a6000
rep 9 pb s0nm64r73 a6000
rep 9 pbc s0nm64r72 a5000
rep 9 pbc s0nm64r73 a5000
rep 9 pb s0nm64r74 a6000
rep 9 pb s0nm64r75 a6000
rep 9 pbc s0nm64r74 a5000
rep 9 pbc s0nm64r75 a5000
rep g pb s0nm64gd50 a6000
rep g pb s0nm64gd25 a6000
rep g pbc s0nm64gd50 a5000
rep g pbc s0nm64gd25 a5000
rep g pb s0nm64gd50r72 a6000
rep g pb s0nm64gd50r73 a6000
rep g pbc s0nm64gd50r72 a5000
rep g pbc s0nm64gd50r73 a5000
rep g pb s0nm64gd70 a6000
rep g pbc s0nm64gd70 a5000
