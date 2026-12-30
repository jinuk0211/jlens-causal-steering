#!/bin/bash
# run.sh without a card and without a model: a stand-in python plays every step. bash tests/run_test.sh
set -u; SRC=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); cp "$SRC/run.sh" "$T/"; cd "$T" || exit 1; mkdir -p bin am4_ctl am9_more
cat > bin/nvidia-smi <<'X'
#!/bin/bash
case "$*" in *compute-apps*) [ -e BUSY ] && echo GPU-1;; *"-i 1"*) echo GPU-1;; *) echo GPU-0;; esac
X
cat > bin/fakepy <<'X'
#!/bin/bash
shift; f=$1; shift 2; s=$1; d=${2:-}; echo "$CUDA_VISIBLE_DEVICES|$f|$s" >> calls
[ -e CRASH_$s ] && { rm CRASH_$s; mkdir -p $d/claims $d/claims_g$CUDA_VISIBLE_DEVICES; touch $d/claims/a $d/claims_g$CUDA_VISIBLE_DEVICES/a; echo boom; exit 1; }
case $s in
 check) echo "first token that differs"; echo CHECK_DONE;; base) echo '[]' > $d/base_rows.json; echo BASE_DONE;; fork) touch $d/fork_1.done $d/fork_2.done; echo FORK_DONE;;
 score) sleep .3; [ -e STOP_AT_SCORE ] && touch STOP; echo SCORE_DONE;; agg) echo AGG_DONE;; choose) [ -e BAD ] && echo "V0 x -> NOT readable" || echo "V0 x -> readable"; echo CHOOSE_DONE;;
 write) [ -e $d/claims/a ] && { echo "item lost"; exit 0; }; sleep .3; echo WRITE_DONE;; report) echo "  base 1"; echo REPORT_DONE;; esac
X
sed -i 's/sleep 10/sleep 0/' run.sh; chmod +x bin/*; export PATH=$T/bin:$PATH PY=$T/bin/fakepy PYV=$T/bin/fakepy
ok() { echo "ok   $1"; }; no() { echo "FAIL $1"; BAD=1; }; BAD=0
t() { if eval "$2"; then ok "$1"; else no "$1"; fi; }
bash run.sh 4b 0 1 > o1 2>&1; t "4b on two cards ends with the report" '[ $(grep -c write calls) = 2 ] && grep -q "base 1" o1 && [ -s am4_ctl/REPORT.txt ]'
rm calls; touch CRASH_write; bash run.sh 4b 0 > o2 2>&1; t "a crash is tried again and its item is given back" '[ $(grep -c write calls) = 2 ] && grep -q "base 1" o2 && [ ! -e am4_ctl/claims/a ]'
touch BUSY; bash run.sh 4b 1 > o3 2>&1; r=$?; t "a card in use is refused" '[ $r = 1 ] && grep -q "has a process" o3'; rm BUSY
rm -f calls; touch STOP_AT_SCORE; bash run.sh 9b 0 1 > o4 2>&1; t "stop: nothing after the step in work" '! grep -qE "agg|choose|write" calls && grep -q stopped o4'; rm STOP_AT_SCORE
rm calls; bash run.sh 9b 0 1 > o5 2>&1; t "9b goes on where it was (no second base and fork)" '! grep -qE "base|fork" calls && grep -q "base 1" o5 && [ -s am9_more/REPORT.txt ]'
rm calls; touch BAD; bash run.sh 9b 0 > o6 2>&1; t "a failed check writes nothing" '! grep -q "|write" calls && grep -q "stay empty" o6'
rm calls am9_more/base_rows.json am9_more/fork_*.done BAD; bash run.sh 9b 0 1 2 > o7 2>&1; t "vLLM gets two of three cards" 'grep -q "^0,1|cptn_am9_more.py|base" calls && [ $(grep -c "|score" calls) = 3 ]'
(flock 8; bash run.sh 4b 0 > o8 2>&1) 8> logs/4b.lock; t "no second run of the same part" 'grep -q "already going" o8'
bash run.sh > o9 2>&1; t "without words it shows how to use it" 'grep -q "check|4b|9b" o9'
rm -r "$T"; [ $BAD = 0 ] && echo TEST_OK run
