#!/bin/bash
# All empty cells of Tables 17 and 18 on two cards that share the 9B work.   bash fast.sh start CARD_A CARD_B | status | stop
# card A: Table 18 4B cell -> Table 17 9B cells -> joins the 9B work of Table 18; card B: the 9B work from the beginning. The same command goes on after a stop or a crash.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
LAB=${LAB:-/home/project-b/LJW}; PY=${PY:-$LAB/tau2-steer/.venv/bin/python}; PYV=${PYV:-$LAB/ontoloop/.venv/bin/python}
export HF_HOME=${HF_HOME:-$LAB/.cache/huggingface} HF_HUB_OFFLINE=1 CUDA_DEVICE_ORDER=PCI_BUS_ID PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 VLLM_WORKER_MULTIPROC_METHOD=spawn SEQS=${SEQS:-192} WRITE_GB=${WRITE_GB:-16} CAPS=${CAPS:-10500,4500,2200,1100,1}
NAP=${NAP:-15}; X=am9_more; mkdir -p logs state
say() { echo "$(date '+%F %T') $*" >> logs/progress.log; }
busy() { local u; u=$(nvidia-smi -i "$1" --query-gpu=uuid --format=csv,noheader) || return 0; nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader | grep -q "$u"; }
halt() { [ -e STOP ] && { say "card $G stopped"; rm -f state/active_*_$G; exit 0; }; return 0; }
free() { local c; for c in "$1"/claims_g$G/*; do [ -e "$c" ] && rm -f "$1/claims/$(basename "$c")" "$c"; done; return 0; }
one() {  # one NAME WORD PYTHON FOLDER ARGS...   a program on this card, three tries; what it had in work is given back
  local N=$1 W=$2 P=$3 D=$4 L=logs/$1_g$G.log i k rc; shift 4
  for i in 1 2 3; do
    halt; grep -q "WEIGHTS CHANGED" "$L" 2>/dev/null && { say "$N card $G FAILED: weights changed on the card"; return 1; }
    if [ -z "$CPU" ]; then for k in 1 2 3 4 5 6 7 8; do busy "$G" || break; sleep "$NAP"; done; busy "$G" && { say "$N card $G FAILED: the card has another process"; return 1; }; fi
    say "$N card $G start $i"; if [ -n "$CPU" ]; then CUDA_VISIBLE_DEVICES= $P -u "$@" > "$L.now" 2>&1; else CUDA_VISIBLE_DEVICES=$G $P -u "$@" > "$L.now" 2>&1; fi; rc=$?; cat "$L.now" >> "$L"
    [ $rc = 0 ] && grep -q "$W" "$L.now" && { say "$N card $G done"; return 0; }
    halt; say "$N card $G rc=$rc, see $L"; free "$D"; sleep "$NAP"
  done; say "$N card $G FAILED three times"; return 1
}
release() { free $X; CUDA_VISIBLE_DEVICES=$G $PY cptn_am9_fast.py --model=q9 release $X > logs/release_g$G.log 2>&1; }  # beginnings that this card had in work
num() { cat "$1" 2>/dev/null || echo 999999; }
got() { case $1 in fork) cat $X/part_*.jsonl 2>/dev/null | wc -l;; score) ls $X/vote 2>/dev/null | grep -cE '\.(pt|none)$';; write9b) cat $X/write/rows_*.jsonl 2>/dev/null | wc -l;; esac; }
taken() { case $1 in fork) ls $X/fclaims 2>/dev/null | wc -l;; score) ls $X/claims 2>/dev/null | grep -c '^vote_';; write9b) ls $X/claims 2>/dev/null | grep -c '^write_';; esac; }
share() {  # share STEP TOTAL ITEMS WORD PYTHON ARGS...   both cards work on it until TOTAL results are there; ITEMS = number of pieces that can be taken
  local S=$1 T=$2 I=$3; shift 3
  while [ "$(got $S)" -lt "$T" ]; do
    halt; [ -e state/failed_$S ] && { say "card $G: $S failed on both cards"; exit 1; }
    if [ "$(taken $S)" -lt "$I" ]; then one $S "$1" "$2" $X "${@:3}" || { release; mkdir state/lost_$S 2>/dev/null || touch state/failed_$S; exit 1; }; else sleep "$NAP"; fi
  done
}
once() {  # once FILE COMMAND...   one of the two cards does it, the other waits for FILE
  local F=$1; shift; [ -e "$F" ] && return 0
  if mkdir "state/lock_$(basename "$F")" 2>/dev/null; then "$@" || { say "FAILED: $*"; rmdir "state/lock_$(basename "$F")"; touch state/failed_once; exit 1; }; touch "$F"; fi
  until [ -e "$F" ]; do halt; [ -e state/failed_once ] && exit 1; sleep "$NAP"; done
}
merge() { CPU=1 one merge MERGE_DONE $PY $X cptn_am9_fast.py --model=q9 merge $X; }
choose() { CPU=1 one agg AGG_DONE $PY $X cptn_am9_more.py --model=q9 agg $X && CPU=1 one choose CHOOSE_DONE $PY $X cptn_am9_more.py --model=q9 choose $X && cp logs/choose_g$G.log.now $X/CHOOSE.txt; }
report() { CPU=1 one report9b REPORT_DONE $PY $X cptn_am9_more.py --model=q9 report $X && cp logs/report9b_g$G.log.now $X/REPORT.txt; }
base() { one base9b TOTALS_DONE $PYV $X cptn_am9_fast.py --model=q9 base $X; }
work9b() {
  until [ -e state/base.ok ]; do halt; [ -e state/failed_once ] && exit 1; sleep "$NAP"; done
  [ -e state/merge.ok ] || share fork "$(num $X/total_fork)" "$(num $X/total_fork)" FORK_PART_DONE $PYV cptn_am9_fast.py --model=q9 fork $X
  once state/merge.ok merge
  [ -e state/choose.ok ] || share score "$(num $X/total_score)" "$(num $X/total_score)" SCORE_DONE $PY cptn_am9_more.py --model=q9 score $X 0 1
  once state/choose.ok choose
  grep -q "NOT readable" $X/CHOOSE.txt && { say "card $G: the check V0 failed again, nothing is written, the three cells stay empty. ALL DONE"; exit 0; }
  share write9b 294 14 WRITE_DONE $PY cptn_am9_more.py --model=q9 write $X 0 1
  once state/report.ok report; say "card $G ALL DONE"
}
same() {  # the stored rows come out again: at least half of them agree for 10 tokens or more
  local v; v=$(grep "first token that differs" "$1" | grep -oE '\[[0-9, ]*\]' | tr -d '[] ' | tr ',' '\n' | awk '{n++; if ($1 >= 10) k++} END {print n + 0, k + 0}')
  say "check: ${v#* } of ${v% *} stored answers agree for 10 tokens or more"; [ "${v% *}" -gt 0 ] && [ $((2 * ${v#* })) -ge "${v% *}" ]
}
laneA() {
  G=$1; free am4_ctl; free ad9_moved; release
  [ -e state/check.ok ] || { one check CHECK_DONE $PY am4_ctl cptn_am4_ctl.py --model=q4 check && same logs/check_g$G.log.now && touch state/check.ok; }
  [ -e state/check.ok ] || say "4B is not written: the check did not pass"
  [ -e state/4b.ok ] || [ ! -e state/check.ok ] || { one write4b WRITE_DONE $PY am4_ctl cptn_am4_ctl.py --model=q4 write am4_ctl 0 1 && CPU=1 one report4b REPORT_DONE $PY am4_ctl cptn_am4_ctl.py --model=q4 report am4_ctl && cp logs/report4b_g$G.log.now am4_ctl/REPORT.txt && touch state/4b.ok; }
  halt
  [ -e state/ad.ok ] || { one write_ad ADWRITE_SHARD_DONE $PY ad9_moved cptn_ad9_moved.py --model=q9 write ad9_moved 0 1 && CPU=1 one report_ad REPORT_DONE $PY ad9_moved cptn_ad9_moved.py --model=q9 report ad9_moved && cp logs/report_ad_g$G.log.now ad9_moved/REPORT.txt && touch state/ad.ok; }
  halt; work9b
}
laneB() { G=$1; release; once state/base.ok base; work9b; }
case $1 in
  stop) touch STOP; echo "what is in work is finished first";;
  status) tail -${2:-14} logs/progress.log; echo "4B $(cat am4_ctl/write/rows_*.jsonl 2>/dev/null | wc -l)/96 answers; AgentDojo $(cat ad9_moved/write_ad/rows_*.jsonl 2>/dev/null | wc -l)/38 prompts; 9B: base $(cat $X/base_part.jsonl 2>/dev/null | wc -l)/14 prompts, beginnings $(got fork)/$(num $X/total_fork), scored $(got score)/$(num $X/total_score), written $(got write9b)/294";;
  start) [ $# = 3 ] && [ "$2" != "$3" ] || { echo "bash fast.sh start CARD_A CARD_B"; exit 1; }
    pgrep -f "fast.sh lane[AB] " > /dev/null && { echo "it is running already"; exit 1; }
    for g in $2 $3; do busy $g && { echo "card $g has a process already"; exit 1; }; done
    rm -f STOP state/failed_* state/active_*; for l in state/lock_* state/lost_*; do [ -d "$l" ] && rmdir "$l"; done
    say "start on cards $2 $3"; setsid nohup bash "$PWD/fast.sh" laneA $2 > logs/laneA.out 2>&1 < /dev/null & setsid nohup bash "$PWD/fast.sh" laneB $3 > logs/laneB.out 2>&1 < /dev/null & sleep 1; echo started;;
  laneA|laneB) $1 $2;;
  *) sed -n 2,3p "$0"; exit 1;;
esac
