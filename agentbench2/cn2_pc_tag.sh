#!/bin/bash
# 12-04 user: concept-neuron scaling on Qwen3.5-9B / Gemma-4-E4B-it (AM). PC Haiku tagging of cn2/<m>/lens_top10.jsonl (cn2_lens.py),
# same prompt version and rule as the 4B run (cn_tag_pc.py unchanged); second pass for failed batches. Log cn2/tag.log.
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
JPY="$AB/.venv-judge/Scripts/python.exe"
cd "$AB/code" || exit 1
LOG=../cn2/tag.log
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
one() {
  m=$1
  say "$m tagging start"
  "$JPY" -I cn_tag_pc.py ../cn2/$m/lens_top10.jsonl ../cn2/$m/tags --batch 100 --concurrency 6 >> ../cn2/$m/tag_run.log 2>&1
  if grep -q '"ERROR"\|"UNTAGGED"' ../cn2/$m/tags/tags.jsonl; then
    say "$m second pass"
    "$JPY" -I cn_tag_pc.py ../cn2/$m/lens_top10.jsonl ../cn2/$m/tags --batch 100 --concurrency 3 >> ../cn2/$m/tag_run.log 2>&1
  fi
  if grep -q '"ERROR"\|"UNTAGGED"' ../cn2/$m/tags/tags.jsonl; then say "$m FAILED rows remain"; else say "$m TAG_DONE"; touch ../cn2/$m/TAG_DONE; fi
}
one q9 &
one g4 &
wait
say "ALL_TAG_DONE"
