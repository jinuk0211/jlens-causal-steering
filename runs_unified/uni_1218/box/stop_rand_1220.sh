#!/bin/bash
# user 12-20 21:2x KST: edits first; the two running PB Q4 random jobs (R72) are stopped and put on hold. Rows stay, they resume later.
cd /workspace/uni || exit 1
for x in "2 461 pf1_q4_R72_s1" "3 467 pf1_q4_R72_s0"; do
  set -- $x
  tail -n 1 logs/lane_g$1.log | grep -q "$3" || { echo "lane $1 is not on $3, skipped"; continue; }
  [ "$(ps -o args= -p $2)" = "/bin/bash /workspace/uni/uni_lane3.sh $1" ] || { echo "pid $2 is not lane $1, skipped"; continue; }
  grep -q "^# hold(.*$3 " queue_pb3.txt || { echo "$3 is not on hold, skipped"; continue; }
  cp ab/ana/pb/runs/uni_$3.jsonl ab/ana/pb/runs/uni_$3.jsonl.bak_editfirst_1220
  supervisorctl stop uni_lane$1
  kill -- -$2 2>/dev/null
  for i in $(seq 1 40); do pgrep -g $2 > /dev/null || break; sleep 1; done
  pgrep -g $2 > /dev/null && { echo "still alive after 40 s:"; pgrep -g $2 -a | cut -c1-120; kill -9 -- -$2; sleep 2; }
  [ -e done/$3 ] && echo "WARNING done/$3 exists"
  rmdir claim/$3 && echo "$3 released, rows $(wc -l < ab/ana/pb/runs/uni_$3.jsonl)"
  supervisorctl start uni_lane$1
done
tail -n 1 ab/ana/pb/runs/uni_pf1_q4_R72_s0.jsonl | python3 -c "import json,sys; json.loads(sys.stdin.read()); print('last row s0 ok')"
tail -n 1 ab/ana/pb/runs/uni_pf1_q4_R72_s1.jsonl | python3 -c "import json,sys; json.loads(sys.stdin.read()); print('last row s1 ok')"
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
for g in 2 3; do tail -n 2 logs/lane_g$g.log; done
