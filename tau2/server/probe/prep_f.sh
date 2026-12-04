#!/bin/bash
# F-run prep (CPU): tmp_f/pool.py = live pilot/pool.py (v3) + probe/patch_pool_f.py ${F_FF:-sadi} (full-forward methods),
# diff -> probe/logs/pool_f.diff, tests probe/test_pool_f.py -> probe/logs/test_pool_f.log.  Live files untouched.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$R/tau2-bench/data F_FF=${F_FF:-sadi}
mkdir -p $R/tmp_f
cp $R/pilot/pool.py $R/tmp_f/pool.py
$R/.venv/bin/python $R/probe/patch_pool_f.py $R/tmp_f/pool.py $F_FF || { echo PATCH_FAILED; exit 1; }
diff -u $R/pilot/pool.py $R/tmp_f/pool.py > $R/probe/logs/pool_f.diff
echo "diff lines $(wc -l < $R/probe/logs/pool_f.diff)"
cd $R/tau2-bench
$R/.venv/bin/python $R/probe/test_pool_f.py > $R/probe/logs/test_pool_f.log 2>&1
grep -c "^ok" $R/probe/logs/test_pool_f.log; grep "^FAIL\|POOL_F_TESTS\|Traceback\|Error" $R/probe/logs/test_pool_f.log | head -20
