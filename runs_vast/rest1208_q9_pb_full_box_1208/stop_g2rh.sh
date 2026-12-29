#!/bin/bash
S=/workspace/pbq; cd $S
for p in $(ps -eo pid,args | awk '/bash (\/workspace\/pbq\/)?lane_q9g.sh 2$/ {print $1}'); do kill -9 $p; echo "killed lane $p"; done
for p in $(ps -eo pid,args | awk -v port="--api http://127.0.0.1:18402/v1" 'index($0, port) && /pb_run.py/ {print $1}'); do kill $p; done
for p in $(ps -eo pid,args | awk '/pb_serve_v4.py/ {print $1}'); do
  e=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep "^PB_TAG=" | cut -d= -f2)
  case "$e" in q9g_*_g2) kill $p; echo "killed server $p $e";; esac
done
sleep 10
python3 - <<'PY'
import glob, json, os
S = "/workspace/pbq"; R = S + "/ana/pb/runs"
ok = set()
for f in glob.glob(f"{R}/q9[fg]_rH1024*.jsonl"):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if "error" not in r:
            ok.add(r["pb"]["task"])
moved = set(open(f"{S}/q9g/to_pb2_s0.txt").read().split())
cd = f"{S}/q9g/claim/rH_s0"
rel = [t for t in os.listdir(cd) if t not in ok and t not in moved]
for t in rel:
    os.rmdir(os.path.join(cd, t))
print("rH_s0 clean rows", len(ok), "released", len(rel), "claimed now", len(os.listdir(cd)))
PY
echo "$(date '+%F %T') g2 stopped in rH_s0 (entered before STOP); its claims released" >> logs/setup.log
