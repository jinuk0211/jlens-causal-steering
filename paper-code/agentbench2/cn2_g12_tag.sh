#!/bin/bash
# 12-08 user: E4B recipe on Gemma-4-12B-it PB. PC Haiku tagging of cn2/g12/lens_top10.jsonl (cn2_lens.py on pb12/ana/ne/dict.npz, L12-36 =
# the s0vt band), same prompt version and rule as the 4B / E4B pools (cn_tag_pc.py unchanged); second pass for failed batches.
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
JPY="$AB/.venv-judge/Scripts/python.exe"
cd "$AB/code" || exit 1
LOG=../cn2/tag.log
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
say "g12 tagging start"
"$JPY" -I cn_tag_pc.py ../cn2/g12/lens_top10.jsonl ../cn2/g12/tags --batch 100 --concurrency 10 >> ../cn2/g12/tag_run.log 2>&1
if grep -q '"ERROR"\|"UNTAGGED"' ../cn2/g12/tags/tags.jsonl; then
  say "g12 second pass"
  "$JPY" -I cn_tag_pc.py ../cn2/g12/lens_top10.jsonl ../cn2/g12/tags --batch 100 --concurrency 4 >> ../cn2/g12/tag_run.log 2>&1
fi
if grep -q '"ERROR"\|"UNTAGGED"' ../cn2/g12/tags/tags.jsonl; then say "g12 FAILED rows remain"; else say "g12 TAG_DONE"; touch ../cn2/g12/TAG_DONE; fi
