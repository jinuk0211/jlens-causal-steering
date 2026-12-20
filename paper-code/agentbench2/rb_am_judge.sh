#!/bin/bash
# Plan B AM (12-09): PC Haiku judge of the U0 rows with the matching cn256 / r1_cn256 / base rows (same conditions and seeds),
# as cn2_judge.sh (judge_am_pc.py cached, three passes for judge errors). Out am_results/rb_am/<m>, <m>_report.txt, chain.log.
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="$AB/.venv-judge/Scripts/python.exe"
R="$AB/am_results/rb_am"
J="$AB/am_results/judge_src_20261203"
LG="$R/chain.log"
say() { echo "$(date '+%F %T') $*" >> "$LG"; }
one() {
  m=$1; shift
  "$PY" -I "$AB/code/rb_am_merge.py" "$R/rows/$m.jsonl" "$@" >> "$LG" 2>&1
  (cd "$AB/code" && "$PY" am_judge_rows.py build "$R/$m" all "$R/rows/$m.jsonl") >> "$LG" 2>&1
  for pass in 1 2 3; do
    say "$m: judge pass $pass"
    (cd "$AB/code" && "$PY" judge_am_pc.py "$R/$m" "$AB/am_repo" --concurrency 6) >> "$R/${m}_run.log" 2>&1
  done
  (cd "$AB/code" && "$PY" am_judge_rows.py report "$R/$m" "$R/rows/$m.jsonl") > "$R/${m}_report.txt" 2>&1
  say "$m: report written"
}
one g4 "$R/rows/g4_U0.jsonl" "$R/rows/g4_cn.jsonl" "$J/g4t_t80_noat.jsonl"
one q9 "$R/rows/q9_U0.jsonl" "$R/rows/q9_cn.jsonl" "$J/l9t_t80.jsonl" "$J/l9t_w0.jsonl"
one q4 "$R/rows/q4_U0.jsonl" "$R/rows/q4_cn.jsonl"
say "RB_AM_JUDGE_DONE"
