#!/bin/bash
B=/home/project-b/LJW/agentbench2; S=$B/rest1208/q9pb
cd $S
cp $B/pbg/ana/pb/tasks.json ana/pb/tasks.json
ln -sfn $B/pbg/ana/pb/scen ana/pb/scen
mv q9g/to_pb.txt to_pb.txt; rmdir q9g
md5sum ana/*.py ana/pb/*.json to_pb.txt | cut -c1-60
ls ana/pb/scen | wc -l; ls ana/pb
bash -n q9pb_lane.sh && bash -n q9pb_wait.sh && echo SYNTAX_OK
source $B/ops/env_ab.sh
cd ana && PB_A=$S/ana PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288 /home/project-b/LJW/ontoloop/.venv/bin/python -c "
import json, pb_common as P
print(P.A, P.PB, P.PBE, P.PBE.exists(), P.MODEL, P.NN)
t = json.load(open(P.PB / 'tasks.json'))
ids = set(open('$S/to_pb.txt').read().split())
sel = [x for x in (t if isinstance(t, list) else t.get('tasks', [])) if x.get('id') in ids]
print('tasks.json entries', len(t) if isinstance(t, list) else type(t), 'moved found', len(sel), 'scen ok', all((P.PB / 'scen' / (x['sid'] + '.json')).exists() for x in sel))
"
cd $S
nohup setsid bash q9pb_wait.sh 2 > /dev/null 2>&1 < /dev/null &
nohup setsid bash q9pb_wait.sh 1 > /dev/null 2>&1 < /dev/null &
sleep 2; tail -2 lane_q9pb.log
