#!/bin/bash
# H3-C prep (CPU): tmp_h3/pool.py = live pilot/pool.py + probe/patch_pool_h3.py, diff to probe/logs/pool_h3.diff,
# dry-run tests probe/test_pool_h3.py -> probe/logs/test_pool_h3.log.  Live files untouched.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$R/tau2-bench/data
mkdir -p $R/tmp_h3 $R/probe/logs
cp $R/pilot/pool.py $R/tmp_h3/pool.py
$R/.venv/bin/python $R/probe/patch_pool_h3.py $R/tmp_h3/pool.py || { echo "PATCH FAILED"; exit 1; }
diff -u $R/pilot/pool.py $R/tmp_h3/pool.py > $R/probe/logs/pool_h3.diff
echo "diff lines: $(wc -l < $R/probe/logs/pool_h3.diff)"
cd $R/tau2-bench
$R/.venv/bin/python $R/probe/test_pool_h3.py > $R/probe/logs/test_pool_h3.log 2>&1
grep -c "^ok" $R/probe/logs/test_pool_h3.log; grep "^FAIL\|POOL_H3_TESTS\|Error\|Traceback" $R/probe/logs/test_pool_h3.log | head -20
