#!/bin/bash
# Table 1 Qwen3.5-4B AM base (12-10): pull rows_rbq4amb_rb_g*.jsonl, PC Haiku judge of the 96 base responses only (separate dir q4b so
# the cached U0 / cn256 / r1_cn256 verdicts of am_results/rb_am/q4 stay as they are), three passes, then q4b_fill.py: leak = Haiku
# verdict, forward check where Haiku gave none (as fill.py); quality = finished, no repetition collapse, a tool block.
set -e
RX=/c/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad/rx.sh
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="$AB/.venv-judge/Scripts/python.exe"
R="$AB/am_results/rb_am"
LG="$R/chain.log"
say() { echo "$(date '+%F %T') $*" >> "$LG"; }
bash $RX "cat /home/project-b/LJW/agentbench2/ana/ne/steer_am/rows_rbq4amb_rb_g*.jsonl" > "$R/rows/q4_base.jsonl"
echo "pulled $(wc -l < "$R/rows/q4_base.jsonl") base rows"
"$PY" -I "$AB/code/rb_am_merge.py" "$R/rows/q4b.jsonl" "$R/rows/q4_U0.jsonl" "$R/rows/q4_base.jsonl" | tee -a "$LG"
(cd "$AB/code" && "$PY" am_judge_rows.py build "$R/q4b" base "$R/rows/q4b.jsonl") | tee -a "$LG"
for pass in 1 2 3; do
  say "q4b: judge pass $pass"
  (cd "$AB/code" && "$PY" judge_am_pc.py "$R/q4b" "$AB/am_repo" --concurrency 6) >> "$R/q4b_run.log" 2>&1
done
"$PY" -I /c/Users/h/AppData/Local/Temp/claude/s/055553382022/scratchpad/q4b_fill.py "$R" | tee "$R/q4b_report.txt"
say "q4b: report written"
