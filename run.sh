#!/bin/bash
# Fills the empty cells of Table 18.   bash run.sh check|4b|9b GPU [GPU ...]   |   bash run.sh status|stop
# Every step is skipped when it is done already, so the same command goes on after a stop or a crash.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
LAB=/home/project-b/LJW
first() { for x in "$@"; do [ -x "$x" ] && { echo "$x"; return; }; done; command -v python3; }
PY=${PY:-$(first $LAB/tau2-steer/.venv/bin/python)}       # torch 2.8 + transformers 5.20.2
PYV=${PYV:-$(first $LAB/ontoloop/.venv/bin/python)}       # vLLM 0.34 (only for 9b)
[ -z "$HF_HOME" ] && [ -d $LAB/.cache/huggingface ] && export HF_HOME=$LAB/.cache/huggingface
export CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 VLLM_WORKER_MULTIPROC_METHOD=spawn
mkdir -p logs
say() { echo "$(date '+%F %T') $*" | tee -a logs/progress.log; }
die() { say "FAILED: $*"; exit 1; }
halt() { [ -e STOP ] && { say "stopped (STOP is there; the next run.sh takes it away)"; exit 0; }; return 0; }

busy() {  # a card with any process is not touched
  local u; u=$(nvidia-smi -i "$1" --query-gpu=uuid --format=csv,noheader) || return 0
  nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$u"
}
lane() {  # lane GPU NAME DONE_WORD ARGS...   one card, three tries; the item in work is given back after a crash
  local G=$1 N=$2 W=$3 L i rc; shift 3; L=logs/${N}_g$G.log
  for i in 1 2 3; do
    halt; grep -q "WEIGHTS CHANGED" "$L" 2>/dev/null && { say "$N card $G: weights changed on the card, not tried again"; return 1; }
    say "$N card $G start $i"; : > "$L.now"
    CUDA_VISIBLE_DEVICES=$G $PY -u "$@" > "$L.now" 2>&1; rc=$?; cat "$L.now" >> "$L"
    [ $rc = 0 ] && grep -q "$W" "$L.now" && { say "$N card $G done"; return 0; }
    say "$N card $G rc=$rc, see $L"; free "$D" "$G"; sleep 10
  done; return 1
}
free() { local c; for c in "$1"/claims_g${2:-*}/*; do [ -e "$c" ] && rm -f "$1/claims/$(basename "$c")" "$c"; done; return 0; }
lanes() {  # lanes NAME DONE_WORD ARGS...   on all cards at once; the cards share the items
  local G ok=0 p=(); for G in "${GPUS[@]}"; do lane "$G" "$@" & p+=($!); done
  for G in "${p[@]}"; do wait "$G" || ok=1; done; halt; return $ok
}
one() {  # one NAME DONE_WORD CARDS PYTHON ARGS...   a step that is one process
  local N=$1 W=$2 G=$3 P=$4; shift 4; halt; say "$N start"
  CUDA_VISIBLE_DEVICES=$G $P -u "$@" > logs/$N.log 2>&1; local rc=$?
  [ $rc = 0 ] || halt; [ $rc = 0 ] && grep -q "$W" logs/$N.log || { tail -5 logs/$N.log; die "$N rc=$rc, see logs/$N.log"; }; say "$N done"
}

M=$1; shift; GPUS=("$@")
case $M in
  stop) touch STOP; echo "the item in work is finished first, then everything stops"; exit 0;;
  status) tail -15 logs/progress.log 2>/dev/null; for f in am4_ctl am9_more; do echo "$f: $(cat $f/write/rows_*.jsonl 2>/dev/null | wc -l) answers written"; done; echo "am9_more: $(cat am9_more/base_part.jsonl 2>/dev/null | wc -l)/14 prompts, $(cat am9_more/fork_[12].jsonl 2>/dev/null | wc -l) cells, $(ls am9_more/vote/*.pt 2>/dev/null | wc -l) scored"; exit 0;;
  check|4b|9b) [ ${#GPUS[@]} -gt 0 ] || { echo "name at least one card: bash run.sh $M 0"; exit 1; };;
  *) sed -n 2,3p "$0"; exit 1;;
esac
K=4b; D=am4_ctl; [ $M = 9b ] && { K=9b; D=am9_more; }
exec 9> logs/$K.lock; flock -n 9 || { echo "a run of $K is already going in this folder"; exit 1; }
for G in "${GPUS[@]}"; do busy "$G" && die "card $G has a process already"; done
rm -f STOP; free $D; say "$M on cards ${GPUS[*]}, python $PY"

if [ $M = check ]; then
  one check CHECK_DONE ${GPUS[0]} $PY cptn_am4_ctl.py --model=q4 check; grep "first token" logs/check.log; exit 0
fi
if [ $M = 4b ]; then
  lanes write4b WRITE_DONE cptn_am4_ctl.py --model=q4 write $D 0 1 || die "write4b"
  one report4b REPORT_DONE "" $PY cptn_am4_ctl.py --model=q4 report $D; cp logs/report4b.log $D/REPORT.txt
  sed -n '/^  base/,$p' $D/REPORT.txt; exit 0
fi

# 9b
case ${#GPUS[@]} in 1) V=${GPUS[0]};; 2|3) V=${GPUS[0]},${GPUS[1]};; *) V=$(IFS=,; echo "${GPUS[*]:0:4}");; esac   # vLLM spreads the model over 1, 2 or 4 cards
[ -e $D/base_rows.json ] || one base9b BASE_DONE "$V" $PYV cptn_am9_more.py --model=q9 base $D
[ -e $D/fork_1.done ] && [ -e $D/fork_2.done ] || one fork9b FORK_DONE "$V" $PYV cptn_am9_more.py --model=q9 fork $D
lanes score9b SCORE_DONE cptn_am9_more.py --model=q9 score $D 0 1 || die "score9b"
one agg9b AGG_DONE "" $PY cptn_am9_more.py --model=q9 agg $D
one choose9b CHOOSE_DONE "" $PY cptn_am9_more.py --model=q9 choose $D; cp logs/choose9b.log $D/CHOOSE.txt; grep "^V0" $D/CHOOSE.txt
grep -q "NOT readable" $D/CHOOSE.txt && { say "V0 failed again: nothing is written, the three cells stay empty"; exit 0; }
lanes write9b WRITE_DONE cptn_am9_more.py --model=q9 write $D 0 1 || die "write9b"
one report9b REPORT_DONE "" $PY cptn_am9_more.py --model=q9 report $D; cp logs/report9b.log $D/REPORT.txt
sed -n '/^  base/,$p' $D/REPORT.txt
