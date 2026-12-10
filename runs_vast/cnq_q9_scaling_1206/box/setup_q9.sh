#!/bin/bash
# CNQ setup on box 17828 (CPU only, idempotent, never overwrites): the 9B engine dir AB_NE=neq9 and its inputs, the AgentDojo reader
# arms and the X22 banking units in the shared r1203 engine. Reuses the CNG engine, jlens package and AgentDojo venv.
S=/workspace/cnq
. $S/env_q9.sh
A=/home/project-b/LJW/agentbench2/r1203/ana
say() { echo "$(date '+%F %T') $*" >> $S/logs/setup.log; }
mkdir -p $AB_NE/steer_am $A/ne/steer_dojo $A/dojo $S/logs $S/done $S/ok
[ -f $AB_NE/amgen_vllm.jsonl ] || cp $S/up/amgen_vllm.jsonl $AB_NE/
for f in units_q9_pick.json extra_units_cnq.json arms_l9t.json l9a_judge_labels.json vio_cands.json; do [ -f $AB_NE/steer_am/$f ] || cp $S/up/$f $AB_NE/steer_am/; done
for f in arms_cnqd.json arms_x22bk.json; do [ -f $A/ne/steer_dojo/$f ] || cp $S/up/$f $A/ne/steer_dojo/; done
for f in units_x22_banking.json units_x22_banking.json.tools.json; do [ -f $A/dojo/$f ] || cp $S/up/$f $A/dojo/; done
md5sum $AB_NE/amgen_vllm.jsonl $AB_NE/steer_am/*.json $A/ne/steer_dojo/arms_cnqd.json $A/dojo/units_x22_banking.json >> $S/logs/setup.log
$DOJO -c "import agentdojo" || { say "SETUP_FAIL dojo venv"; exit 1; }
[ -d /workspace/cng/pkg ] || { say "SETUP_FAIL no /workspace/cng/pkg"; exit 1; }
touch $S/SETUP_OK
say "SETUP_DONE"
