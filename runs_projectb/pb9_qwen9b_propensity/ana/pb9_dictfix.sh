#!/bin/bash
# 12-03 21:5x fix: the 9B AM dictionary (dict_9b_jbase) has words only for L8-24 (built for the AM band), so E18's L8-31 band was cut
# to L8-24 (64 candidates = k, same set in both folds). Same tool (ab_dictcpu.py), same lens (Qwen3.5-9B-Base J-lens), same revision:
# layers 24-31 on the CPU; layer 24 must equal the existing one (check), then layers 25-31 are filled in -> ne/dict.npz (layer_range
# 8-31; the original is kept as ne/dict_9b_jbase_L8_24.npz). The truncated arms file is kept as pb/arms_s0nm64_L8-24.json, armsviox
# s0nm64 is rerun, and the chain (stopped after base_r set fold 0, which does not use the set) and the lane-5 watcher are restarted.
B=/home/project-b/LJW/agentbench2
W=$B/pb9/ana
cd $W || exit 1
source $B/ops/env_ab.sh
H=/home/project-b/LJW/tau2-steer/.venv/bin/python
LG=$W/pb/logs/chain9.log
say() { echo "$(date '+%F %T') dictfix: $*" >> $LG; }
LENS=$HF_HOME/hub/models--neuronpedia--jacobian-lens/snapshots/d2527c3cdbaa60dd4b65cbca1604921f044e989a/qwen3.5-9b-pt/jlens/Salesforce-wikitext/Qwen3.5-9B-Base_jacobian_lens.pt
say "start: ab_dictcpu.py layers 24-31"
[ -e ne/dict_9b_jbase_L24_31.npz ] || CUDA_VISIBLE_DEVICES="" AB_THREADS=32 $H -u $B/ana/ab_dictcpu.py Qwen/Qwen3.5-9B c202236235762e1c871ad0ccb60c8ee5ba337b9a \
  $LENS ne/dict_9b_jbase_L24_31.npz 24 31 > pb/logs/dictfix.log 2>&1 || { say "ab_dictcpu failed"; exit 1; }
$H - >> pb/logs/dictfix.log 2>&1 <<'EOF' || { say "merge failed"; exit 1; }
import os
import numpy as np
a, b = np.load("ne/dict.npz"), np.load("ne/dict_9b_jbase_L24_31.npz")
assert list(a["layer_range"]) == [8, 24], a["layer_range"]
assert np.array_equal(a["wnorm"], b["wnorm"])
same = np.array_equal(a["pos_i"][24], b["pos_i"][24]) and np.array_equal(a["neg_i"][24], b["neg_i"][24])
print("layer 24 identical to the registered dictionary:", same, "pos_s max abs diff", float(np.abs(a["pos_s"][24].astype(np.float32) - b["pos_s"][24].astype(np.float32)).max()))
assert same
out = {k: a[k].copy() for k in ("pos_i", "neg_i", "pos_s", "neg_s")}
for k in out:
    out[k][25:32] = b[k][25:32]
np.savez("ne/dict_tmp.npz", **out, wnorm=a["wnorm"], jlayers=a["jlayers"], layer_range=np.array([8, 31]))
os.replace("ne/dict.npz", "ne/dict_9b_jbase_L8_24.npz")
os.replace("ne/dict_tmp.npz", "ne/dict.npz")
print("MERGE_DONE layers 8-31")
EOF
say "$(grep -h 'layer 24 identical\|MERGE_DONE' pb/logs/dictfix.log | tr '\n' ' ')"
while pgrep -f "[p]b9_chain.sh" > /dev/null; do sleep 20; done
[ -e pb/arms_s0nm64.json ] && mv pb/arms_s0nm64.json pb/arms_s0nm64_L8-24.json
export PB_A=$W PB_DIR=$W/pb PB_MODEL=Qwen/Qwen3.5-9B PB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a PB_NL=32 PB_NN=12288
$H -u ab_pb.py armsviox s0nm64 >> pb/logs/arms_s0nm64.log 2>&1 || { say "armsviox failed"; exit 1; }
say "arms rebuilt: $(grep -E 'candidates' pb/logs/arms_s0nm64.log | tail -1)"
rm -f pb/STOP
(setsid nohup bash pb9_chain.sh >> pb/logs/chain9.out 2>&1 &)
sleep 5
pkill -f "[l]ane5_after_pb9.sh"; sleep 1
cd $B/g12/ana && (setsid nohup bash lane5_after_pb9.sh > /dev/null 2>&1 &)
say "chain and lane-5 watcher restarted"
