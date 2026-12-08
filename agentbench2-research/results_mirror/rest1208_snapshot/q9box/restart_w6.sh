#!/bin/bash
# rest1208 17:0x: W=8 thrashed the prefix cache (KV 94-100%, hit rate 16-27% vs 72-92% at W=6), so restart the v2 9B lanes on GPUs 0-2
# with W=6. Claims of tasks without a clean row (in flight when killed) are released, except the deferred fold-0 claims.
S=/workspace/pbq; cd $S
say() { echo "$(date "+%F %T") $*" >> $S/logs/setup.log; }
touch $S/STOP
for p in $(ps -eo pid,args | awk '/bash (\/workspace\/pbq\/)?lane_q9g.sh [012]$/ {print $1}'); do kill -9 $p; echo "killed lane $p"; done
for G in 0 1 2; do
  PORT=$((18400 + G))
  for p in $(ps -eo pid,args | awk -v port="--api http://127.0.0.1:$PORT/v1" 'index($0, port) && /pb_run.py/ {print $1}'); do kill $p; echo "killed runner $p"; done
done
for p in $(ps -eo pid,args | awk '/pb_serve_v4.py/ {print $1}'); do
  e=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep "^PB_TAG=" | cut -d= -f2)
  case "$e" in q9g_*) kill $p; echo "killed server $p $e";; esac
done
for i in $(seq 1 30); do
  busy=$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits | awk -F', ' '$1 < 3 && $2 > 1000' | wc -l)
  [ "$busy" = 0 ] && break; sleep 5
done
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
python3 - <<'PY'
import glob, json, os
S = "/workspace/pbq"; R = S + "/ana/pb/runs"
for ph, arm in (("base", "base"), ("H_s0", "H1024"), ("rH_s0", "rH1024")):
    ok = set()
    for f in glob.glob(f"{R}/q9[fg]_{arm}_*.jsonl"):
        for l in open(f, encoding="utf-8"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if "error" not in r:
                ok.add(r["pb"]["task"])
    dp = f"{S}/q9g/deferred_{ph}.txt"
    deferred = set(open(dp).read().split()) if os.path.exists(dp) else set()
    cd = f"{S}/q9g/claim/{ph}"
    rel = [t for t in os.listdir(cd) if t not in ok and t not in deferred]
    for t in rel:
        os.rmdir(os.path.join(cd, t))
    print(ph, "clean rows", len(ok), "released", len(rel), "claimed now", len(os.listdir(cd)))
PY
sed -i 's#W=${Q9_W:-8}#W=${Q9_W:-6}#' $S/lane_q9g.sh $S/lane_q9g_s1.sh
grep -c 'W=${Q9_W:-6}' $S/lane_q9g.sh $S/lane_q9g_s1.sh
rm -f $S/STOP
for G in 0 1 2; do setsid nohup bash $S/lane_q9g.sh $G > /dev/null 2>&1 < /dev/null & done
say "v2 9B lanes restarted on GPUs 0-2 with W=6 (W=8 thrashed the prefix cache)"
