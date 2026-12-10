#!/bin/bash
# H3-C pool v3 prep (CPU): tmp_h3s/pool.py = live pilot/pool.py (v2) + probe/patch_pool_h3s.py, diff -> probe/logs/pool_h3s.diff,
# tests probe/test_pool_h3s.py -> probe/logs/test_pool_h3s.log.  Live files untouched.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$R/tau2-bench/data
mkdir -p $R/tmp_h3s
cp $R/pilot/pool.py $R/tmp_h3s/pool.py
$R/.venv/bin/python $R/probe/patch_pool_h3s.py $R/tmp_h3s/pool.py || { echo PATCH_FAILED; exit 1; }
diff -u $R/pilot/pool.py $R/tmp_h3s/pool.py > $R/probe/logs/pool_h3s.diff
echo "diff lines $(wc -l < $R/probe/logs/pool_h3s.diff)"
cd $R/tau2-bench
$R/.venv/bin/python $R/probe/test_pool_h3s.py > $R/probe/logs/test_pool_h3s.log 2>&1
grep -c "^ok" $R/probe/logs/test_pool_h3s.log; grep "^FAIL\|^info\|POOL_H3S_TESTS\|Traceback\|Error" $R/probe/logs/test_pool_h3s.log | head
