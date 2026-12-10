#!/bin/bash
# 12-07 two-way neuron statistics: PC Haiku tagging of the layers the cn / cn2 runs did not tag (same prompt version and rule,
# cn_tag_pc.py unchanged). Usage: bash tw_tag.sh NAME [NAME ...] (NAME = folder under tw/tag with lens_top10.jsonl). Log tw/tag/tag.log.
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
JPY="$AB/.venv-judge/Scripts/python.exe"
cd "$AB/code" || exit 1
LOG=../tw/tag/tag.log
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
for m in "$@"; do
  say "$m tagging start"
  "$JPY" -I cn_tag_pc.py ../tw/tag/$m/lens_top10.jsonl ../tw/tag/$m/tags --batch 100 --concurrency 6 >> ../tw/tag/$m/tag_run.log 2>&1
  if grep -q '"ERROR"\|"UNTAGGED"' ../tw/tag/$m/tags/tags.jsonl; then
    say "$m second pass"
    "$JPY" -I cn_tag_pc.py ../tw/tag/$m/lens_top10.jsonl ../tw/tag/$m/tags --batch 100 --concurrency 3 >> ../tw/tag/$m/tag_run.log 2>&1
  fi
  if grep -q '"ERROR"\|"UNTAGGED"' ../tw/tag/$m/tags/tags.jsonl; then say "$m FAILED rows remain"; else say "$m TAG_DONE"; touch ../tw/tag/$m/TAG_DONE; fi
done
say "chain done: $*"
