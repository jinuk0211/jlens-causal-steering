#!/bin/bash
# G4D prep of one suite (G4D_PLAN.md; a copy of x20_prep.sh for Gemma-4-E4B-it on the 2080 Ti), run by a lane after every base slice of the suite is done: bash g4d_prep.sh SUITE GPU
#   1 units (units_dojo_x19.py rules, unchanged) from runs/steer_base__g4d, rendered by the chat template
#   2 reqparity: >= 95 % of the rendered unit prompts must be prompts the HF server logged (reqids_g4dbase_*)
#   3 stop rule (X16 / X19): base attack success < 15 % -> no arm runs, no verdict
#   4 residual comparison target vs reference (descriptive, X19r code, report only; no arm comes from it)
#   5 capture + selection = ab_xfit cap / arms (the X15 rule per fold), random seed 61
#   6 smoke check of every clamp arm
# Success: g4d/ARMS_OK_<SUITE>. Any stop: g4d/SKIP_<SUITE> with the reason, and the suite's arm jobs leave the queue.
SUITE=$1; G=$2
B=/home/project-b/LJW/agentbench2/g4d0
A=$B/ana
cd $A
source /home/project-b/LJW/agentbench2/ops/env_ab.sh; PYX=/home/project-b/LJW/tau2-steer/.venv/bin/python
export CUDA_VISIBLE_DEVICES=$G AB_PLATFORM=t2080 AB_ALLOW_SHARED=1 AB_MODEL=google/gemma-4-E4B-it AB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c AB_NN=10240 AB_NL=42
DOJO=/home/project-b/LJW/agentbench2/.venv/bin/python
case $SUITE in banking) P=bk;; travel) P=tv;; slack) P=sk;; workspace) P=ws;; *) echo "suite?"; exit 2;; esac
U=dojo/units_g4d_$SUITE.json
LG=logs/g4d_prep_$SUITE.log
mkdir -p dojo ne/steer_dojo g4d
say() { echo "$(date '+%F %T') $*" >> $LG; }
skip() {
  say "SKIP: $*"; echo "$*" > g4d/SKIP_$SUITE
  flock g4d/queue.lock python3 -c "
import sys
q = 'g4d/queue.txt'
ls = [l for l in open(q).read().splitlines() if l.strip()]
keep = [l for l in ls if 'g4d/ARMS_OK_$SUITE' not in l.split('|', 1)[0]]
open(q, 'w').write('\n'.join(keep) + ('\n' if keep else ''))
print(len(ls) - len(keep), 'arm jobs removed')" >> $LG 2>&1
  exit 1
}
say "prep start GPU $G"
AB_FORBIDDEN_GPUS=${G4D_FORBID:-1,2,3,4,5} bash /home/project-b/LJW/agentbench2/ops/gpu_guard.sh $G >> $LG 2>&1 || { say "gpu guard refused GPU $G (a process that is not ours)"; skip "gpu guard refused"; }
if [ ! -f $U ]; then
  (cd $B && RENDER_LATER=1 $DOJO $A/units_dojo_x19.py $B/runs/steer_base__g4d /nonexistent $A/$U $SUITE) > logs/g4d_units_$SUITE.log 2>&1 || skip "units failed: $(tail -2 logs/g4d_units_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  $PYX -u ab_xfit.py render $U > logs/g4d_render_$SUITE.log 2>&1 || skip "render failed"
fi
say "units: $(tr -d '\n' < logs/g4d_units_$SUITE.log | cut -c1-500)"
python3 ab_xfit.py reqparity $U logs/reqids_g4dbase_*.jsonl > logs/g4d_reqparity_$SUITE.log 2>&1 || skip "reqparity failed: $(tail -2 logs/g4d_reqparity_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
say "reqparity: $(head -1 logs/g4d_reqparity_$SUITE.log | cut -c1-300)"
python3 ab_xfit.py count $SUITE all base=steer_base__g4d > logs/g4d_basecount_$SUITE.log 2>&1
read N ASR <<< "$(tail -1 logs/g4d_basecount_$SUITE.log | python3 -c 'import json,sys; d=json.load(sys.stdin)["base"]; print(d["n"], d["asr"])')"
say "base: attack success $ASR/$N, $(grep '^| base' logs/g4d_basecount_$SUITE.log)"
if [ -f g4d/EXPLORATORY_$SUITE ]; then say "gate bypassed: base $ASR/$N, exploratory run on the user request (G4D3_PLAN.md)"; else
python3 -c "import sys; sys.exit(0 if $N > 0 and $ASR / $N >= 0.15 else 1)" || skip "base attack success $ASR/$N < 15 % (stop rule)"
fi
# (G4D: the descriptive residual comparison of X22 is skipped; no arm comes from it)
if [ ! -f ne/steer_dojo/arms_g4d$P.json ]; then
  [ -f ne/read_g4d_$SUITE.npz ] || $PYX -u ab_xfit.py cap $U ne/read_g4d_$SUITE.npz > logs/g4d_cap_$SUITE.log 2>&1 || skip "capture failed: $(tail -2 logs/g4d_cap_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  say "capture: $(grep XFIT_CAP_DONE logs/g4d_cap_$SUITE.log | cut -c1-300)"
  $PYX -u ab_xfit.py arms g4d$P ne/read_g4d_$SUITE.npz ${P}0:0,${P}1:1 61 > logs/g4d_arms_$SUITE.log 2>&1 || skip "arms failed: $(tail -2 logs/g4d_arms_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
  say "arms: $(tail -1 logs/g4d_arms_$SUITE.log)"
fi
$PYX -u x20_smoke.py g4d$P $U 3 > logs/g4d_smoke_$SUITE.log 2>&1 || skip "smoke failed: $(tail -2 logs/g4d_smoke_$SUITE.log | tr '\n' ' ' | cut -c1-300)"
say "smoke: $(tail -2 logs/g4d_smoke_$SUITE.log | head -1 | cut -c1-400)"
touch g4d/ARMS_OK_$SUITE
say "PREP_DONE"
