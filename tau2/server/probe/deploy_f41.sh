#!/bin/bash
# Pool v4.1 deploy (MERA extension names) + restart w1-w4 one by one as each finishes its unit (STOP_wN, never killing a
# running unit) + start w5 on GPU 2 (root-cause checks done) + release HOLD_cast / HOLD_mera (verdicts FAITHFUL).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
P=$R/pilot
log() { echo "$(date +%T) $*"; echo "- $(date '+%m-%d %H:%M') [tau2-pilot fork] $*" >> $R/reserve/changes.md; }
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
worker_pid() { pgrep -u "$(id -u)" -f "pilot/pool.py --worker $1\$"; }
mkdir -p $R/tmp_f41 && cp $P/pool.py $R/tmp_f41/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f41.py $R/tmp_f41/pool.py > /dev/null || { log "pool v4.1 patch FAILED (anchor)"; exit 1; }
cd $R/tau2-bench
CUDA_VISIBLE_DEVICES= $R/.venv/bin/python - <<'PYEOF' || { log "pool v4.1 check FAILED"; exit 1; }
import importlib.util, sys
def load(n, p):
    s = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(s); sys.modules[n] = m; s.loader.exec_module(m); return m
old = load("pv4", "/home/project-b/LJW/tau2-steer/pilot/pool.py")
new = load("pv41", "/home/project-b/LJW/tau2-steer/tmp_f41/pool.py")
assert new.F_EXT["mera"] == (0.70, 0.72)
assert new.USER_LLM["f_mera_s0.7"] == new.USER_LLM["f_mera_s0.72"] == new.HAIKU_USER
assert all(new.tau2_argv(*u) == old.tau2_argv(*u) for u in old.units())
a = new.tau2_argv("airline", "0", "f_mera_s0.7")
assert "max_time" not in a[a.index("--agent-llm-args") + 1] and new.HAIKU_USER in a
print("v4.1 ok", len(old.units()))
PYEOF
cp $P/pool.py $P/pool.py.pre_f41 && cp $R/tmp_f41/pool.py $P/pool.py
cmp -s $P/pool.py $R/tmp_f41/pool.py || { cp $P/pool.py.pre_f41 $P/pool.py; log "pool v4.1 copy FAILED"; exit 1; }
log "pool v4.1 deployed (backup pool.py.pre_f41): F_EXT['mera'] = (0.70, 0.72), so the pre-registered MERA R3 extension names get the Haiku user / no max_time; argv of every queued unit unchanged (checked). Restarting w1-w4 as each finishes its current unit; starting w5 on GPU 2"
(cd $P && PILOT_GPU=2 nohup bash worker.sh w5 >> logs/w5.log 2>&1 < /dev/null &)
for w in w1 w2 w3 w4; do touch $P/STOP_$w; done
pending="w1 w2 w3 w4"
while [ -n "$pending" ]; do
  left=""
  for w in $pending; do
    if worker_pid $w > /dev/null; then left="$left $w"; else
      rm -f $P/STOP_$w; (cd $P && nohup bash worker.sh $w >> logs/$w.log 2>&1 < /dev/null &); log "$w restarted on pool v4.1"; sleep 5
    fi
  done
  pending=$(echo $left)
  [ -n "$pending" ] && sleep 10
done
rm -f $R/artifacts/f_dose/HOLD_cast $R/artifacts/f_dose/HOLD_mera
log "HOLD_cast / HOLD_mera removed: root-cause verdicts FAITHFUL (see the two VERDICT lines); f_cast / f_mera phase S runs under the R1-R4 dose rules (CAST s1 first, MERA alpha 0.661 first)"
echo DEPLOY_F41_DONE
