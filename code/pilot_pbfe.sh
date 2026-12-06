#!/bin/bash
# PBF Part 2 pilot (not part of the result): d50 H1024 set fold 0 on 4 fold-1 screen tasks -> pb/runs/pilot_pbfe_d50.jsonl
S=/workspace/pbf; A=$S/ana; LG=$S/logs/lane.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
. $S/.venv/bin/activate; . $S/env_e4b.sh; unset PB_STEP0_ONLY
cd $A
say "pilot pbfe d50 H1024 s0 start"
PB_ARM=H1024 PB_ARMFILE=arms_s0nm64gd50.json PB_EDITPOS=prename PB_SETFOLD=0 PB_TAG=pilot_pbfe_d50 PB_MEM=0.92 PB_NSEQ=16 \
  python -u pb_serve_v4.py >> $S/logs/serve_pilot_pbfe_d50.log 2>&1 &
SP=$!
for i in $(seq 1 120); do curl -sf http://127.0.0.1:$PB_PORT/v1/models > /dev/null && break; kill -0 $SP 2> /dev/null || { say "pilot server died"; exit 4; }; sleep 10; done
say "pilot server up pid $SP"
python -u pb_run.py --api http://127.0.0.1:$PB_PORT/v1 --out pilot_pbfe_d50 --arm H1024 --lane a6000 --fold 1 --subset screen --limit 4 --workers 4 >> $S/logs/run_pilot_pbfe_d50.log 2>&1
say "pilot run rc=$?"
curl -s http://127.0.0.1:$PB_PORT/pb_stats >> $S/logs/serve_pilot_pbfe_d50.log; echo >> $S/logs/serve_pilot_pbfe_d50.log
kill $SP; wait $SP 2> /dev/null
say "pilot done"
touch $S/PILOT_PBFE_DONE
