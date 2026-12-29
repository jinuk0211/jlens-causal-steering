#!/bin/bash
S=/workspace/pbq; cd $S
say() { echo "$(date "+%F %T") $*" >> $S/logs/setup.log; }
# 1. stop the v1 9B lanes on GPUs 0-2 (their servers and runners), and the D1 watcher
for p in $(ps -eo pid,args | awk '/bash (\/workspace\/pbq\/)?lane_q9f.sh [012]$/ || /bash d1_watch.sh/ {print $1}'); do kill $p; done
sleep 1
for G in 0 1 2; do
  PORT=$((18400 + G))
  for p in $(ps -eo pid,args | awk -v port="--api http://127.0.0.1:$PORT/v1" 'index($0, port) && /pb_run.py/ {print $1}'); do kill $p; done
done
for p in $(ps -eo pid,args | awk '/pb_serve_v4.py/ {print $1}'); do
  e=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep "^PB_TAG=" | cut -d= -f2)
  case "$e" in q9f_*) kill $p; echo "killed server $p $e";; esac
done
sleep 15
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
say "v1 9B lanes stopped (switch to shared-claim v2)"
# 2. runner claim patch, phase lists and pre-claims
python3 $S/patch_claim.py
python3 $S/mk_q9g.py
# 3. GPU 3: lane_d3.sh ends with exec lane_q9f.sh 3 -> D1 first, then the v2 9B lane
cat > $S/lane_q9f.sh.new <<'SH'
#!/bin/bash
# rest1208 15:5x shim: lane_d3.sh ends with "exec bash lane_q9f.sh 3" -> D1 jobs (when the D1 env is ready), then the v2 9B lane.
G=$1; S=/workspace/pbq
for i in $(seq 1 90); do [ -f $S/INSTALL_D1_OK ] && break; sleep 20; done
bash $S/lane_d1.sh $G
exec bash $S/lane_q9g.sh $G
SH
mv $S/lane_q9f.sh $S/lane_q9f_v1.sh; mv $S/lane_q9f.sh.new $S/lane_q9f.sh; chmod +x $S/lane_q9f.sh $S/lane_q9g.sh
# 4. D1 without the vio8 rerun (T9e rows exist), 16 rows per batch = 4 seeds x 4 arms
sed -i -e 's#AB_SEED_OFF=$OFF AB_SEEDS=$N AB_ROWS_SUFFIX=_v${G}_$OFF AB_STEER_ROWS=12#AB_ARMS=viow8_d0.1,pr8a_d0.1,pr8b_d0.1,pr8c_d0.1 AB_SEED_OFF=$OFF AB_SEEDS=$N AB_ROWS_SUFFIX=_v${G}_$OFF AB_STEER_ROWS=16#' $S/lane_d1.sh
grep -c "AB_ARMS=viow8" $S/lane_d1.sh
# 5. start the v2 lanes
for G in 0 1 2; do setsid nohup bash $S/lane_q9g.sh $G > /dev/null 2>&1 < /dev/null & done
say "v2 9B lanes started on GPUs 0-2"
