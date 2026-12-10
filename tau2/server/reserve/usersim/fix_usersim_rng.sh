#!/bin/bash
# Fix the user-server RNG race and restart the D7s stress set with reproducible user sampling.
# 1) STOP w1-w4 (exit after the current unit)  2) restart the 9B user server with seeding inside the lock
# 3) determinism check (same T=0.7 request twice)  4) archive pre-fix d7s outputs  5) restart w1-w4
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
T=$R/tau2-bench
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [h-04] $*" >> $R/reserve/changes.md; }
touch $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
log "user-server RNG race: torch.manual_seed ran outside the generate lock, so sampled (T>0) user turns were not reproducible with concurrent workers (paired d7obs/d7c10 diverged at user turns without any regeneration). Detect (greedy) unaffected; u9b fitx episodes are valid samples but not reproducible. STOP_w1-4 set; waiting for current units."
while pgrep -u "$(id -u)" -f "pilot/pool.py --worker" > /dev/null; do sleep 20; done
log "workers exited"
old=$(pgrep -u "$(id -u)" -f "LJW/tau2-steer/.venv/bin/python server.py")
[ -n "$old" ] && kill $old
sleep 8
cp $R/reserve/usersim/server.py.new $R/reserve/usersim/server.py
cd $R/reserve/usersim
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=2
setsid -f $R/.venv/bin/python server.py >> server.log 2>&1 < /dev/null
for i in $(seq 1 90); do curl -s -m 3 http://127.0.0.1:18090/health | grep -q '"ok": true' && break; sleep 10; done
if ! curl -s -m 3 http://127.0.0.1:18090/health | grep -q '"ok": true'; then log "user server did NOT come back; workers stay stopped"; exit 1; fi
req='{"messages":[{"role":"system","content":"You are a customer calling an airline about a delayed flight. Reply in two sentences."},{"role":"user","content":"Hi! How can I help you today?"}],"temperature":0.7,"seed":3}'
a=$(curl -s -m 120 -X POST http://127.0.0.1:18090/generate -H 'Content-Type: application/json' -d "$req" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])")
b=$(curl -s -m 120 -X POST http://127.0.0.1:18090/generate -H 'Content-Type: application/json' -d "$req" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])")
if [ "$a" = "$b" ]; then det=identical; else det=DIFFERENT; fi
log "user server restarted with the seeding fix; determinism check (same T=0.7 request twice): $det"
mkdir -p $T/data/simulations/pilot_d7s_prefix/airline $T/data/jlens-telemetry/pilot_d7s_prefix/airline
n=0
for c in $T/data/simulations/pilot/airline/d7obs_s* $T/data/simulations/pilot/airline/d7c10_s*; do
  [ -d "$c" ] && mv "$c" $T/data/simulations/pilot_d7s_prefix/airline/ && n=$((n+1))
done
for c in $T/data/jlens-telemetry/pilot/airline/d7obs_s* $T/data/jlens-telemetry/pilot/airline/d7c10_s*; do
  [ -d "$c" ] && mv "$c" $T/data/jlens-telemetry/pilot_d7s_prefix/airline/
done
mkdir -p $P/claims_d7s_prefix
for f in $P/claims/airline_*_d7*; do [ -e "$f" ] && mv "$f" $P/claims_d7s_prefix/; done
log "pre-fix D7s outputs archived to data/{simulations,jlens-telemetry}/pilot_d7s_prefix ($n condition dirs); d7 claims -> pilot/claims_d7s_prefix; all 84 D7s units will rerun"
if [ "$det" != identical ]; then log "determinism check failed; workers NOT restarted"; exit 1; fi
rm -f $P/STOP_w1 $P/STOP_w2 $P/STOP_w3 $P/STOP_w4
for w in w1 w2 w3 w4; do
  (cd $P && setsid -f bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null)
  sleep 20
done
log "D7s restarted: w1-w4 on GPU 5 with the fixed user server"
echo FIX_DONE
