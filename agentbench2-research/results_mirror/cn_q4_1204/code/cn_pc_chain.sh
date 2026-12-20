#!/bin/bash
# Concept-neuron scaling (spec 12-04): the PC half of the schedule. Git Bash on the PC, RX / RCP = ssh / scp wrappers to project-b.
#   1 Haiku tagging of every sent neuron (cn_tag_pc.py; a second pass fills batches that failed; the cache makes it free)
#   2 AM selection on the PC from the archived scan (D:\ljw-server-archive) -> cn/sel_am/arms_cnam.json -> server ne/steer_am/
#   3 tags -> server ana/cn/; PB selection on the server CPU (pb/cap_s0) -> pb/arms_cnpb<N>.json
#   4 cn_chain.sh plan: AM and PB jobs into cn/q_hi.txt for the lanes (cn_lane.sh)
# A step that fails is logged and the later steps still run where they can (AM and PB are independent).
# Usage: RX=... RCP=... bash cn_pc_chain.sh      log: ../cn/pc_chain.log
set -u
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
C="$AB/code"; CN="$AB/cn"
JPY="$AB/.venv-judge/Scripts/python.exe"
NPY="/c/Users/h/Documents/ChatGPT/vlm interpretability/neuron-explorer/.venv/Scripts/python.exe"
AR=D:/ljw-server-archive/jlens-20261130/agentbench2/ana/ne
TJ=$(cygpath -w /c/Users/h/.cache/huggingface/hub/models--Qwen--Qwen3.5-4B/snapshots/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer.json)
SV=project-b@<project-b-ip>:/home/project-b/LJW/agentbench2/ana
LOG="$CN/pc_chain.log"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
cd "$C" || exit 1
say "1 tagging start"
"$JPY" -I cn_tag_pc.py ../cn/lens_top10.jsonl ../cn/tags --batch 100 --concurrency 8 >> "$LOG" 2>&1
if grep -q '"ERROR"' ../cn/tags/tags.jsonl; then
  say "1 some batches failed, second pass"
  "$JPY" -I cn_tag_pc.py ../cn/lens_top10.jsonl ../cn/tags --batch 100 --concurrency 4 >> "$LOG" 2>&1
fi
if grep -q '"ERROR"\|"UNTAGGED"' ../cn/tags/tags.jsonl; then
  say "1 FAILED: tags still have ERROR / UNTAGGED rows; stopping before selection"
  exit 1
fi
say "1 tagging done: $(tr -d '\n ' < ../cn/tags/pools.json | grep -o '"labels":{[^}]*}\|"AM_pool[^,]*\|"AM_grid":\[[^]]*\]\|"PB_pool[^,]*\|"PB_grid":\[[^]]*\]' | tr '\n' ' ')"
say "2 AM selection"
if "$NPY" -I cn_select.py am ../cn/tags/tags.jsonl $AR/dict.npz $AR/amscan_s1.npy $AR/amscan_s1_meta.json ../cn/ref/am_refstats.npz ../cn/sel_am \
    --tok "$TJ" >> "$LOG" 2>&1 < /dev/null; then
  if $RX 'test -e /home/project-b/LJW/agentbench2/ana/ne/steer_am/arms_cnam.json'; then
    say "2 server already has ne/steer_am/arms_cnam.json, not overwritten"
  else
    $RCP ../cn/sel_am/arms_cnam.json $SV/ne/steer_am/ && say "2 arms_cnam.json uploaded"
  fi
else
  say "2 AM selection FAILED (see log)"
fi
say "3 PB selection on the server"
$RCP ../cn/tags/tags.jsonl ../cn/tags/pools.json $SV/cn/ && \
  $RX 'cd /home/project-b/LJW/agentbench2/ana; source ../ops/env_ab.sh; TJ=$(ls $HF_HOME/hub/models--Qwen--Qwen3.5-4B/snapshots/*/tokenizer.json); nice -n 10 /home/project-b/LJW/tau2-steer/.venv/bin/python cn_select.py pb cn/tags.jsonl ne/dict.npz pb/cap_s0 pb/units_s0.json search/am/refstats.npz pb --prefix cnpb --tok $TJ' >> "$LOG" 2>&1 \
  && say "3 PB arms written" || say "3 PB selection FAILED (see log)"
say "4 plan"
$RX 'cd /home/project-b/LJW/agentbench2/ana; bash cn_chain.sh plan; cat cn/q_hi.txt' >> "$LOG" 2>&1
say "PC_CHAIN_DONE"
