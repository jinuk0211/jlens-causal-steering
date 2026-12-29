#!/bin/bash
# cn2 (12-04): PC Haiku judge of the 9B / E4B concept-neuron AM rows, one model after the other as its 6 amwin jobs finish
# (cn2/ana/jobs_done.txt). Rows fetched from the server (condition suffix @q9/@g4 removed, as judge_slots.sh 12-03), judged with
# judge_am_pc.py (cached; two more passes for judge errors), report cn2_am_report.py against the registered base / vio8 judgements.
# q9 only (started early 12-04 23:2x, when the 9B rows were complete; cn2_judge.sh reaches q9 later and reuses the cache).
# Out: am_results/cn2_judge/<m>, <m>_report.txt; log am_results/cn2_judge/chain.log
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="$AB/.venv-judge/Scripts/python.exe"
S=/c/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad
SRV=/home/project-b/LJW/agentbench2/cn2/ana
R="$AB/am_results/cn2_judge"
mkdir -p "$R/rows"
LG="$R/chain.log"
say() { echo "$(date '+%F %T') $*" >> "$LG"; }
done_n() { timeout 120 bash $S/rx.sh "grep -c '^am $1 ' $SRV/jobs_done.txt" 2>/dev/null || echo 0; }
one() {
  m=$1; d=$2; vio=$3; reg=$4; shift 4
  until [ "$(done_n $m)" -ge 6 ]; do sleep 120; done
  say "$m: 6 AM jobs done, fetching rows"
  timeout 600 bash $S/rx.sh "cat $SRV/$d/steer_am/rows_cn*_s200*.jsonl" > "$R/rows/raw_$m.jsonl"
  "$PY" -I -c "
import json,re,sys
seen=set(); n=0
with open(sys.argv[2],'w',encoding='utf-8') as o:
    for l in open(sys.argv[1],encoding='utf-8'):
        r=json.loads(l); r['condition']=re.sub(r'@(q9|g4)$','',r['condition']); k=(r['condition'],r['arm'],r['seed'])
        if k in seen: continue
        seen.add(k); n+=1; o.write(json.dumps(r,ensure_ascii=False)+'\n')
print(n)
" "$R/rows/raw_$m.jsonl" "$R/rows/$m.jsonl" >> "$LG" 2>&1
  (cd "$AB/code" && "$PY" am_judge_rows.py build "$R/$m" all "$R/rows/$m.jsonl") >> "$LG" 2>&1
  for pass in 1 2 3; do
    say "$m: judge pass $pass"
    (cd "$AB/code" && "$PY" judge_am_pc.py "$R/$m" "$AB/am_repo" --concurrency 6) >> "$R/${m}_run.log" 2>&1
  done
  (cd "$AB/code" && "$PY" cn2_am_report.py "$R/$m" "$AB/am_results/$reg" $vio "$R/rows/$m.jsonl" "$@") > "$R/${m}_report.txt" 2>&1
  say "$m: report written"
}
J="$AB/am_results/judge_src_20261203"

one q9 ne9 vio8_9b l9c_judge "$J/l9t_t80.jsonl" "$J/l9t_w0.jsonl"
say "CN2_JUDGE_Q9_DONE"
