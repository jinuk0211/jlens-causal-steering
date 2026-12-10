#!/bin/bash
# cf prep (CPU): tmp_cf/poolcf = live pool.py + patch_pool_cf.py; dry-run checks (probe/test_pool_cf.py).
R=/home/project-b/LJW/tau2-steer
rm -rf $R/tmp_cf && mkdir -p $R/tmp_cf/poolcf
cp $R/pilot/pool.py $R/tmp_cf/poolcf/pool.py
$R/.venv/bin/python $R/probe/patch_pool_cf.py $R/tmp_cf/poolcf/pool.py || exit 1
diff $R/pilot/pool.py $R/tmp_cf/poolcf/pool.py
cd $R/tau2-bench && CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/test_pool_cf.py > $R/probe/logs/test_pool_cf.log 2>&1
echo "rc $?"; cat $R/probe/logs/test_pool_cf.log
