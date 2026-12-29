#!/bin/bash
# st6 GPU 5 chain (12-09): AM q4 capture + arms + smoke -> PB g4 smoke (6 units) -> PB g4 full capture + arms -> AM g4 capture + arms +
# smoke -> AM q4 full -> AM g4 full. Each step waits for its memory; a failed step stops the chain. Stop: touch st6/STOP_G5.
S=/home/project-b/LJW/agentbench2/st6
LG=$S/logs/g5chain.log
say() { echo "$(date '+%F %T') $*" >> $LG; }
run() { [ -e $S/STOP_G5 ] && { say "STOP"; exit 0; }; say "step: $*"; "$@"; local rc=$?; say "rc=$rc: $*"; [ $rc = 0 ] || exit $rc; }
until [ -e $S/locks/PBCAP_DONE_q4 ]; do sleep 30; done
run bash $S/am/st6_amrun.sh q4 5 smoke
run bash $S/st6_pbcap.sh g4 5 0 1 smk 6
[ -e $S/locks/PBCAP_g4_smk.MERGED ] || { say "g4 PB smoke not merged"; exit 8; }
run bash $S/st6_pbcap.sh g4 5 0 1 cap 0
run bash $S/am/st6_amrun.sh g4 5 smoke
run bash $S/am/st6_amrun.sh q4 5 full
run bash $S/am/st6_amrun.sh g4 5 full
say "G5CHAIN_DONE"
