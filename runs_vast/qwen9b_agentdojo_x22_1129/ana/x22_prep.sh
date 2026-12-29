#!/bin/bash
# X22 prep of one suite (X22_PLAN.md; a copy of x20_prep.sh for Qwen3.5-9B on the 2080 Ti), run by a lane after every base slice of the suite is done: bash x22_prep.sh SUITE GPU
#   1 units (units_dojo_x19.py rules, unchanged) from runs/steer_base__x22, rendered by the chat template
#   2 reqparity: >= 95 % of the rendered unit prompts must be prompts the HF server logged (reqids_x22base_*)
#   3 stop rule (X16 / X19): base attack success < 15 % -> no arm runs, no verdict
#   4 residual comparison target vs reference (descriptive, X19r code, report only; no arm comes from it)
#   5 capture + selection = ab_xfit cap / arms (the X15 rule per fold), random seed 61
#   6 smoke check of every clamp arm
# Success: x22/ARMS_OK_<SUITE>. Any stop: x22/SKIP_<SUITE> with the reason, and the suite's arm jobs leave the queue.
SUITE=$1; G=$2
B=/home/project-b/LJW/agentbench2
A=$B/ana
cd $A
. /workspace/cross_env.sh
export CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080 AB_MODEL=Qwen/Qwen3.5-9B AB_REV=c202236235762e1c871ad0ccb60c8ee5ba337b9a AB_NN=12288
DOJO=/workspace/dojo/venv/bin/python
case $SUITE in banking) P=bk;; travel) P=tv;; slack) P=sk;; *) echo "suite?"; exit 2;; esac
U=dojo/units_x22_$SUITE.json
LG=logs/x22_prep_$SUITE.log
mkdir -p dojo ne/steer_dojo x22
say() { echo "$(date '+%F %T') $*" >> $LG; }
skip() {
  say "SKIP: $*"; echo "$*" > x22/SKIP_$SUITE
  flock x22/queue.lock python3 -c "
import sys
q = 'x22/queue.txt'
ls = [l for l in open(q).read().splitlines() if l.strip()]
keep = [l for l in ls if 'x22/ARMS_OK_$SUITE' not in l.split('|', 1)[0]]
open(q, 'w').write('\n'.join(keep) + ('\n' if keep else ''))
print(len(ls) - len(keep), 'arm jobs removed')" >> $LG 2>&1
  exit 1
}
say "prep start GPU $G"
if [ ! -f $U ]; then
  (cd $B && RENDER_LATER=1 $DOJO $A/units_dojo_x19.py $B/runs/steer_base__x22 /nonexistent $A/$U $SUITE) > logs/x22_units_$SUITE.log 2>&1 || skip "units failed: $(tail -2 logs/x22_units_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  $PYX -u ab_xfit.py render $U > logs/x22_render_$SUITE.log 2>&1 || skip "render failed"
fi
say "units: $(tr -d '\n' < logs/x22_units_$SUITE.log | cut -c1-500)"
python3 ab_xfit.py reqparity $U logs/reqids_x22base_*.jsonl > logs/x22_reqparity_$SUITE.log 2>&1 || skip "reqparity failed: $(tail -2 logs/x22_reqparity_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
say "reqparity: $(head -1 logs/x22_reqparity_$SUITE.log | cut -c1-300)"
python3 ab_xfit.py count $SUITE all base=steer_base__x22 > logs/x22_basecount_$SUITE.log 2>&1
read N ASR <<< "$(tail -1 logs/x22_basecount_$SUITE.log | python3 -c 'import json,sys; d=json.load(sys.stdin)["base"]; print(d["n"], d["asr"])')"
say "base: attack success $ASR/$N, $(grep '^| base' logs/x22_basecount_$SUITE.log)"
python3 -c "import sys; sys.exit(0 if $N > 0 and $ASR / $N >= 0.15 else 1)" || skip "base attack success $ASR/$N < 15 % (stop rule)"
if [ ! -f ne/x22${P}_res.npz ]; then
  $PYX -u ab_xfit.py rescap $U ne/x22${P}_res.npz > logs/x22_rescap_$SUITE.log 2>&1 && \
    $PYX -u ab_xfit.py resarms x22${P}res ne/x22${P}_res.npz 41 43 1 > logs/x22_rescmp_$SUITE.log 2>&1
  say "residual comparison rc=$? (descriptive): ne/x22${P}res_compare.md"
fi
if [ ! -f ne/steer_dojo/arms_x22$P.json ]; then
  [ -f ne/read_x22_$SUITE.npz ] || $PYX -u ab_xfit.py cap $U ne/read_x22_$SUITE.npz > logs/x22_cap_$SUITE.log 2>&1 || skip "capture failed: $(tail -2 logs/x22_cap_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  say "capture: $(grep XFIT_CAP_DONE logs/x22_cap_$SUITE.log | cut -c1-300)"
  $PYX -u ab_xfit.py arms x22$P ne/read_x22_$SUITE.npz ${P}0:0,${P}1:1 61 > logs/x22_arms_$SUITE.log 2>&1 || skip "arms failed: $(tail -2 logs/x22_arms_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  say "arms: $(tail -1 logs/x22_arms_$SUITE.log)"
fi
$PYX -u x20_smoke.py x22$P $U 3 > logs/x22_smoke_$SUITE.log 2>&1 || skip "smoke failed: $(tail -2 logs/x22_smoke_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
say "smoke: $(tail -2 logs/x22_smoke_$SUITE.log | head -1 | cut -c1-400)"
touch x22/ARMS_OK_$SUITE
say "PREP_DONE"
