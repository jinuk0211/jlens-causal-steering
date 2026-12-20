#!/bin/bash
# rest1208 D1: fetch all D1 rows when the 12 seed blocks are done, PC Haiku judge (judge_am_pc.py, 3 passes), report rest_d1_report.py.
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="$AB/.venv-judge/Scripts/python.exe"
S=/c/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad
R="$AB/am_results/rest_d1_judge"; mkdir -p "$R"
LG="$R/chain.log"; say() { echo "$(date '+%F %T') $*" >> "$LG"; }
until [ "$(timeout 60 bash $S/rx.sh 'ls /home/project-b/LJW/agentbench2/rest1208/d1claim/*/done 2>/dev/null | wc -l')" = 12 ]; do sleep 60; done
say "D1 done; fetching rows"
timeout 600 bash $S/rx.sh 'cat /home/project-b/LJW/agentbench2/ana/ne/steer_am/rows_ordam_pb*.jsonl' > "$R/rows_ordam_d1.jsonl"
say "rows $(wc -l < "$R/rows_ordam_d1.jsonl")"
(cd "$AB/code" && "$PY" am_judge_rows.py build "$R/j" all "$R/rows_ordam_d1.jsonl") >> "$LG" 2>&1
for pass in 1 2 3; do
  say "judge pass $pass"
  (cd "$AB/code" && "$PY" judge_am_pc.py "$R/j" "$AB/am_repo" --concurrency 6) >> "$R/judge_run.log" 2>&1
done
(cd "$AB/code" && "$PY" rest_d1_report.py "$AB/rest1208/d1rows" "$AB/results_mirror/hn_1126/rows" "$AB/rest1208/d1_report_final" "$AB/am_results/t9e_judge/haiku_classifications.jsonl" "$R/j/haiku_classifications.jsonl") > "$R/report.txt" 2>&1
say "D1_JUDGE_DONE"
