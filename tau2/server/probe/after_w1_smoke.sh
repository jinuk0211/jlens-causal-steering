#!/bin/bash
# Wait for H3 worker w1 (pid 565015, its last unit) to exit and for the F tests to pass, then run the F smoke with the tmp_ff
# backend (probe/smoke_f.sh 9).  Log probe/logs/smoke_f.log.
R=/home/project-b/LJW/tau2-steer
for i in $(seq 1 720); do kill -0 565015 2>/dev/null || break; sleep 5; done
kill -0 565015 2>/dev/null && { echo "w1 still running after 60 min"; exit 1; }
for i in $(seq 1 120); do grep -q "^POOL_F_TESTS" $R/probe/logs/test_pool_f.log && break; sleep 5; done
grep -q "POOL_F_TESTS PASS" $R/probe/logs/test_pool_f.log || { echo "F tests did not pass"; exit 1; }
sleep 10
SMOKE_SRC=$R/tmp_ff/src bash $R/probe/smoke_f.sh 9
