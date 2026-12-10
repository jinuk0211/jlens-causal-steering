#!/bin/bash
# H prep (CPU): tmp_h/poolh = live pool.py + patch_pool_h.py; dry-run checks (probe/test_pool_h.py).
R=/home/project-b/LJW/tau2-steer
rm -rf $R/tmp_h && mkdir -p $R/tmp_h/poolh
cp $R/pilot/pool.py $R/tmp_h/poolh/pool.py
$R/.venv/bin/python $R/probe/patch_pool_h.py $R/tmp_h/poolh/pool.py || exit 1
diff $R/pilot/pool.py $R/tmp_h/poolh/pool.py
cd $R/tau2-bench && CUDA_VISIBLE_DEVICES= $R/.venv/bin/python $R/probe/test_pool_h.py > $R/probe/logs/test_pool_h.log 2>&1
echo "rc $?"; cat $R/probe/logs/test_pool_h.log
