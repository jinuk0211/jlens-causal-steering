#!/bin/bash
# rbn (12-09): PC Haiku judge of the 12B nothing-to-fix rows (base + rbw bulk arms U0/R b08/b32), as r1203 judge_new.sh kind n:
# fetch rows_rbn12*.jsonl, strip @g12, build, three judge passes, am_collateral.py report -> am_results/rbn_judge/rbn12_report.txt.
# (am mode: Haiku re-judge of the rbw AM rows; stopped 12-09 14:4x, user "필요없는것들은 돌리지마"; 12B AM stays on the forward check as plan B.)
set -u
SP="/c/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad"
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
PY="$AB/.venv-judge/Scripts/python.exe"
R="$AB/am_results/rbn_judge"
S=/home/project-b/LJW/agentbench2/g12/ana/ne12/steer_am
mkdir -p "$R/rows"
LG="$R/chain.log"
say() { echo "$(date '+%F %T') $*" >> "$LG"; }
fetch() {  # fetch NAME GLOB...
  local nm=$1; shift
  timeout 300 bash "$SP/rx.sh" "cd $S && cat $*" > "$R/rows/raw_$nm.jsonl" 2> /dev/null
  "$PY" -I -c "
import json,re,sys
seen=set(); n=0
with open(sys.argv[2],'w',encoding='utf-8') as o:
    for l in open(sys.argv[1],encoding='utf-8'):
        r=json.loads(l); r['condition']=re.sub(r'@\w+$','',r['condition']); k=(r['condition'],r['arm'],r['seed'])
        if k in seen: continue
        seen.add(k); n+=1; o.write(json.dumps(r,ensure_ascii=False)+'\n')
print(n)
" "$R/rows/raw_$nm.jsonl" "$R/rows/$nm.jsonl"
}
judge() {  # judge NAME KIND(n|am) [ARMS]
  local t=$1 k=$2 arms=${3:-all}
  (cd "$AB/code" && "$PY" am_judge_rows.py build "$R/$t" $arms "$R/rows/$t.jsonl") >> "$LG" 2>&1
  for pass in 1 2 3; do
    say "$t judge pass $pass"
    (cd "$AB/code" && "$PY" judge_am_pc.py "$R/$t" "$AB/am_repo" --concurrency 6) >> "$R/${t}_run.log" 2>&1
  done
  if [ $k = n ]; then (cd "$AB/code" && "$PY" am_collateral.py "$R/$t" "$R/rows/$t.jsonl") > "$R/${t}_report.txt" 2>&1
  else (cd "$AB/code" && "$PY" am_judge_rows.py report "$R/$t" "$R/rows/$t.jsonl") > "$R/${t}_report.txt" 2>&1; fi
  say "$t report written"
}
case ${1:-all} in
  am) say "rbw12 rows $(fetch rbw12 'rows_rbw12[abc].jsonl rows_g12t[abc].jsonl')"; judge rbw12 am base,U0_b08,R_b08,U0_b32,R_b32 ;;
  n) say "rbn12 rows $(fetch rbn12 'rows_rbn12*.jsonl')"; judge rbn12 n ;;
esac
say "RBN_JUDGE_DONE ${1:-all}"
