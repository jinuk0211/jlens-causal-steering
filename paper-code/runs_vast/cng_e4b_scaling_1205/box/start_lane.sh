#!/bin/bash
# start the CNG lane once setup is done (also used by supervisor after a container restart)
S=/workspace/cng
until [ -f $S/SETUP_OK ]; do grep -q SETUP_FAIL $S/logs/setup.log 2>/dev/null && { echo "setup failed"; exit 1; }; sleep 30; done
[ -f $S/STOP ] && exit 0
exec bash $S/lane.sh
