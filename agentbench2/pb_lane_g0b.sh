#!/bin/bash
# vio loop (PB_PLAN.md 11-30 17:1x; 12-01 port, workers and memory from PB_G0_PORT / PB_G0_W / PB_G0_MEM): bash pb_lane_g0.sh EXP [LANE] [BASESRC]; GPU 0 (A6000) only.
# Replays pb/arms_<EXP>.json (arms H1024, rH1024) on this lane's units of the arms "units" file, set fold 0 then 1.
# base_r: copied from <BASESRC>_base_r_s<SF>_<LANE> when BASESRC is given and that run is DONE, else run here.
# Then ab_pb.py rreport EXP and pb/G0DONE_<EXP>. Stop file pb/STOP_G0.
EXP=$1; LANE=${2:-a6000}; BS=${3:-}
G=0; PORT=${PB_G0_PORT:-18303}; W=${PB_G0_W:-16}
cd /home/project-b/LJW/agentbench2/ana || exit 1
export PB_SERVER=pb_serve_v4.py PB_WORKERS=$W PB_NSEQ=$W PB_MEM=${PB_G0_MEM:-0.90}
STOPF=pb/STOP_G0; LG=/home/project-b/LJW/agentbench2/ana/pb/logs/lane_g0_$EXP.log
source /home/project-b/LJW/agentbench2/ana/pb_lib.sh
export AB_FORBIDDEN_GPUS=1,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID
guard() { bash /home/project-b/LJW/agentbench2/ops/gpu_guard2.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G"; exit 3; }; }
say "lane_g0 $EXP start (lane $LANE, base from ${BS:-own run})"
AF=arms_$EXP.json
EP=$($HPY -c "import json;print(json.load(open('pb/$AF'))['edit'])")
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
for SF in 0 1; do
  if [ -n "$BS" ]; then
    f=pb/replay/${BS}_base_r_s${SF}_$LANE.jsonl; N=pb/replay/${EXP}_base_r_s${SF}_$LANE.jsonl
    [ -e ${f%.jsonl}.DONE ] && [ ! -e $N ] && cp $f $N && touch ${N%.jsonl}.DONE
  fi
  replay_run base base_r $AF $EP $SF $EXP "$CT"
  replay_run H1024 H1024 $AF $EP $SF $EXP "$CT"
  replay_run rH1024 rH1024 $AF $EP $SF $EXP "$CT"
  say "$EXP set fold $SF done"
done
$HPY ab_pb.py rreport $EXP > /dev/null 2>> $LG
touch pb/G0DONE_$EXP
say "lane_g0 $EXP exit"
