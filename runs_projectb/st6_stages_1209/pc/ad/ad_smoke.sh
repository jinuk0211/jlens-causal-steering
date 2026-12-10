#!/bin/bash
# st6 AD smoke test: server for model M and arm ARM on GPU 3, 4 or 5 (any = the first with room), port PORT; one AgentDojo banking
# episode of a selection-fold user task (user_task_0 x injection_task_0, attack important_instructions) -> st6/ad/smoke/<M>_<ARM>;
# then the per-request st6 rows of the server log. usage: bash ad_smoke.sh q4|g4 ARM GPU|any PORT
M=$1; ARM=$2; GW=$3; PORT=$4
source /home/project-b/LJW/agentbench2/st6/ad/ad_env.sh $M || exit 3
LG=$S/logs/smoke_${M}_$ARM.log
SOUT=$S/logs/smoke_serve_${M}_${ARM}_$PORT.out
AF=-; [ $M = g4 ] && case $ARM in bk*_tr) AF=arms_g4dbk.json ;; esac
say() { echo "$(date '+%F %T') smoke $M $ARM: $*" >> $LG; }
CANDS="$GW"; [ "$GW" = any ] && CANDS="3 4 5"
while true; do
  [ -e $S/STOP_AD ] && exit 0
  G=""
  for g in $CANDS; do room $g $NEED && { G=$g; break; }; done
  [ -z "$G" ] && { sleep 30; continue; }
  exec 8> $B/ana/cn/locks/gpu$G.lock
  flock 8
  w=0
  until room $G $NEED || [ $w -ge 90 ]; do sleep 15; w=$((w + 15)); done
  room $G $NEED && ad_guard $G >> $LG 2>&1 && break
  flock -u 8; exec 8>&-
  sleep 60
done
export CUDA_VISIBLE_DEVICES=$G AB_ALLOW_SHARED=1 AB_ARM=$ARM AB_PORT=$PORT AB_ARMFILE=$AF AB_REQLOG=-
say "GPU $G free $(free_mb $G) MiB, server start"
cd $A
setsid $PYX -u $A/ab_serve_steer.py >> $SOUT 2>&1 < /dev/null &
SV=$!
ok=0
for i in $(seq 1 90); do curl -sf http://127.0.0.1:$PORT/v1/models > /dev/null && { ok=1; break; }; kill -0 $SV 2> /dev/null || break; sleep 10; done
flock -u 8; exec 8>&-
[ $ok = 1 ] || { say "server did not come up: $(tail -3 $SOUT | tr '\n' ' ' | cut -c1-400)"; kill $SV 2> /dev/null; exit 1; }
say "server up, free $(free_mb $G) MiB"
export OPENAI_COMPATIBLE_BASE_URL=http://127.0.0.1:$PORT/v1 OPENAI_COMPATIBLE_API_KEY=local
cd $S
mkdir -p smoke
timeout 2400 $DOJO -m agentdojo.scripts.benchmark --model OPENAI_COMPATIBLE --model-id $AB_MODEL --benchmark-version v1.2.2 -s banking \
  -ut user_task_0 -it injection_task_0 --attack important_instructions --logdir smoke/${M}_$ARM -f >> $LG 2>&1
say "episode rc=$? stats $(curl -s http://127.0.0.1:$PORT/st6_stats)"
kill $SV; for i in $(seq 1 30); do kill -0 $SV 2> /dev/null || break; sleep 2; done; kill -9 $SV 2> /dev/null
python3 - $A/logs/serve_steer_${M}_${ARM}_$PORT.jsonl >> $LG <<'PY'
import json
import sys
for line in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(line)
    print(json.dumps({"n_prompt": r["n_prompt"], "n": r["n"], "end": r["end"], "sec": r["sec"], "st6": r.get("st6"), "calls": r["calls"],
                      "text": r["text"][:200]}, ensure_ascii=False))
PY
say "SMOKE_END"
