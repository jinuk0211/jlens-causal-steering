#!/bin/bash
# After the GPU 4 chain ends with q9n done, take the last q9d condition on GPU 4 (tag q9dz; rows_q9dz.jsonl is seen by q9d's glob).
cd /home/project-b/LJW/agentbench2/r1203/ana
LG=logs/helper_q9dz.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
say "waiting for q9n_DONE and the GPU 4 chain to exit"
while true; do
  if [ -f ne9/steer_am/q9n_DONE ] && ! pgrep -f "run_1203.sh 4 q9" > /dev/null; then break; fi
  if grep -q CHAIN_STOPPED logs/chain_q9.log || { grep -q "STOP file" logs/chain_q9.log && [ ! -f ne9/steer_am/q9n_DONE ]; }; then say "GPU 4 chain did not finish q9n; helper not started"; exit 1; fi
  sleep 20
done
last=$(python3 -c "import json;print(sorted(json.load(open('ne9/steer_am/arms_q9d.json'))['conditions'])[-1])")
if grep -q "\"condition\": \"$last\"" ne9/steer_am/rows_q9d.jsonl 2>/dev/null; then say "q9d already reached $last; helper not needed"; exit 0; fi
python3 - "$last" <<'PY'
import json, sys
s = json.load(open("ne9/steer_am/arms_q9d.json"))
s["conditions"] = [sys.argv[1]]
json.dump(s, open("ne9/steer_am/arms_q9dz.json", "w"))
PY
say "helper start on GPU 4: $last"
NAME=q9dz ./run_1203v2.sh 4 q9 q9dz
say "helper end"
