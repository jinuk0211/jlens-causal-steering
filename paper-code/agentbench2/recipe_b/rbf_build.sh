#!/bin/bash
# Plan B full AgentDojo scope (12-09, user "다른 벤치마크테이블 돌린것처럼 다 돌려야지"): rb_select.py dojo per model x capture x
# selection fold, same rule as arms_rb<M>ad.json (fold 0 of the banking capture). Selection fold A runs on the user tasks of fold 1 - A
# of the same suite, as the reader caps (dojo_suite.py run_folds). 4B: read_dojo.npz holds banking and travel units together (as in
# plan B), so its fold-A set serves both suites. E4B: banking and slack (travel below the 15% gate, as tab:dojo-all).
# Output recipe_b_out/full/arms_rb<M>ad_<sel>.json; sel = bk|tr|sl|bt + selection fold.
set -e
W="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="/c/Users/h/Documents/ChatGPT/vlm interpretability/neuron-explorer/.venv/Scripts/python.exe"
A=/d/ljw-server-archive
O="$W/recipe_b_out/full"
SEL="$W/code/recipe_b/rb_select.py"
q4() { "$PY" "$SEL" dojo --tag rbq4ad_$1 --tags "$W/cn/tags/tags.jsonl" --layers 8 24 --dict $A/jlens-20261130/agentbench2/ana/ne/dict.npz \
        --resnorm "$W/adjl/q4ref/refstats.npz" --nn 9216 --read "$2" --fold $3 --out "$O"; }
q9() { "$PY" "$SEL" dojo --tag rbq9ad_$1 --tags "$W/cn2/q9/tags/tags.jsonl" --layers 8 24 --dict $A/jlens-20261130/agentbench2/ana/ne9/dict_9b_jbase.npz \
        --resnorm $A/jlens-20261130/agentbench2/ana/ne9/amscan_s1_resnorm.npy --nn 12288 --read "$2" --fold $3 --out "$O"; }
g4() { "$PY" "$SEL" dojo --tag rbg4ad_$1 --tags "$W/cn2/g4/tags/tags.jsonl" --layers 10 31 --dict $A/g12-pbg-20261204/pbg/ana/ne/dict.npz \
        --resnorm "/c/Users/h/Documents/ChatGPT/vlm interpretability/work/github-results-20261125/agentbench2-research/results_mirror/gemma_pilot_1129/am/g4_resnorm.npy" \
        --nn 10240 --read "$2" --fold $3 --out "$O"; }
TW=$A/tw-20261207/agentbench2
for f in 0 1; do
  q4 bt$f $A/jlens-20261130/agentbench2/ana/ne/read_dojo.npz $f
  q4 sl$f $TW/tw/out/q4_slack.npz $f
  q9 bk$f $TW/tw/out/q9_banking.npz $f
  q9 tr$f $TW/tw/out/q9_travel.npz $f
  q9 sl$f $TW/tw/out/q9_slack.npz $f
  g4 bk$f $TW/tw/out/g4_banking.npz $f
  g4 sl$f $TW/g4d0/ana/ne/read_g4d_slack.npz $f
done
# 12B (added 12-09 15:3x): plan B budget 0.04 sets (parity with arms_rbg12ad.json), then on the server rb_dojo_final + rbw bulk-norm
# transform (rbf/rbf_g12_bulk.py): arms U0b08_mtr, Rb08_mtr (N d^2 = 0.08 on the bulk norm, as Table 2) and base.
g12() { "$PY" "$SEL" dojo --tag rbg12ad_$1 --tags "$W/cn2/g12/tags/tags.jsonl" --layers 12 36 --dict $A/g12-pbg-20261204/g12/ana/ne12/dict.npz \
        --resnorm "$W/code/recipe_b/rbf/refstats_g12.npz" --nn 15360 --budget 0.04 --read "$2" --fold $3 --out "$O"; }
# for f in 0 1; do for s in banking:bk travel:tr slack:sl; do g12 ${s#*:}$f $A/g12-pbg-20261204/g12/ana/ne/read_g4d_${s%%:*}.npz $f; done; done
