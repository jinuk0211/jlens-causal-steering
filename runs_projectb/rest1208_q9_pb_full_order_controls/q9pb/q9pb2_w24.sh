#!/bin/bash
S=/home/project-b/LJW/agentbench2/rest1208/q9pb; cd $S
touch STOP2
for p in $(ps -eo pid,args | awk 'index($0, "bash q9pb2_lane.sh") && !index($0, "awk") {print $1}'); do kill -9 $p; echo "killed lane $p"; done
for G in 3 4 5; do
  PORT=$((18460 + G))
  for p in $(ps -eo pid,args | awk -v port="--api http://127.0.0.1:$PORT/v1" 'index($0, port) && index($0, "pb_run.py") {print $1}'); do kill $p; done
done
for p in $(ps -eo pid,args | awk 'index($0, "pb_serve_v4.py") && !index($0, "awk") {print $1}'); do
  e=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep "^PB_TAG=" | cut -d= -f2)
  case "$e" in q9pb_*_g[345]) kill $p; echo "killed server $p $e";; esac
done
for i in $(seq 1 30); do
  busy=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits | awk -F', ' '$1 >= 3 && $2 > 1000' | wc -l)
  [ "$busy" = 0 ] && break; sleep 5
done
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
/home/project-b/LJW/ontoloop/.venv/bin/python - <<'PY'
import glob, json, os
S = "/home/project-b/LJW/agentbench2/rest1208/q9pb"
for ph, arm in (("H_s0", "H1024"), ("rH_s0", "rH1024"), ("H_s1", "H1024"), ("rH_s1", "rH1024")):
    ok = set()
    for f in glob.glob(f"{S}/ana/pb/runs/q9pb_{arm}_*.jsonl"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r:
                ok.add(r["pb"]["task"])
    cd = f"{S}/claim2/{ph}"
    rel = [t for t in os.listdir(cd) if t not in ok]
    for t in rel:
        os.rmdir(os.path.join(cd, t))
    print(ph, "released", len(rel), "claimed now", len(os.listdir(cd)))
PY
sed -i 's#\[ -f $S/STOP \] && { say STOP; exit 0; }#[ -f $S/STOP2 ] \&\& { say STOP2; exit 0; }#' q9pb2_lane.sh
grep -c 'STOP2' q9pb2_lane.sh
rm -f STOP2
for G in 3 4 5; do Q9_W=24 nohup setsid bash q9pb2_lane.sh $G > /dev/null 2>&1 < /dev/null & sleep 1; done
echo "$(date '+%F %T') q9pb2 lanes restarted with W=24 (KV 734k tokens)" >> lane_q9pb2.log
