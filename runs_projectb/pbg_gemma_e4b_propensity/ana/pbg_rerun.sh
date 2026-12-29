#!/bin/bash
# E4B dev replays H1024 and rH1024 again with the Gemma edit (12-04 01:3x): G4AM_PROTOCOL.md step 6, residual add at the block output
# ("radd" in pb/arms_s0nm64g.json, pbg_radd.py; same neurons and dose as before). Set folds 0 and 1 one after the other on GPU 1 (GPU 2
# runs the 9B confirmation). base_r rows (no edit) are kept. Then rreport s0nm64g and pb/CHAING_DONE. Stop file pb/STOP, log chaing.log.
LANE=a6000
W=/home/project-b/LJW/agentbench2/pbg/ana
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
export PB_SERVER=pb_serve_v4.py PB_WORKERS=24 PB_NSEQ=24 PB_MEM=0.92
STOPF=pb/STOP; LG=$W/pb/logs/chaing.log
G=1; PORT=18471
source $W/pb_lib.sh
export AB_FORBIDDEN_GPUS=0,2,3,4,5 CUDA_DEVICE_ORDER=PCI_BUS_ID AB_PLATFORM=pbg AB_MODEL=$PB_MODEL AB_REV=$PB_REV
AF=arms_s0nm64g.json
grep -q '"radd"' pb/$AF || { say "rerun: $AF has no radd"; exit 2; }
say "rerun: H1024, rH1024 with the Gemma residual add at the block output (G4AM step 6), set folds 0 then 1 on GPU 1"
CT=$($HPY -c "import json;print(','.join(json.load(open('pb/$AF'))['cats']))")
for SF in 0 1; do
  replay_run H1024 H1024 $AF prename $SF s0nm64g "$CT"
  say "rerun: $(grep -h -o '"radd_rows": [0-9]*' pb/logs/serve_replay_s0nm64g_H1024_s${SF}_$LANE.log | tail -1)"
  replay_run rH1024 rH1024 $AF prename $SF s0nm64g "$CT"
  say "set fold $SF done (residual add)"
done
$HPY ab_pb.py rreport s0nm64g > /dev/null 2>> $LG
touch pb/CHAING_DONE
say "chaing done: $(grep pooled pb/rreport_s0nm64g.md)"
