#!/bin/bash
# Zip-fix prep (CPU only; live tree untouched): tmp_zip/src = live tau2-bench/src + patch_backend_zip.py,
# probe/test_zipfix.py, and the existing backend/agent pytest files on the live tree and on tmp_zip.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_VISIBLE_DEVICES=
export TAU2_DATA_DIR=$R/tau2-bench/data
rm -rf $R/tmp_zip && mkdir -p $R/tmp_zip
cp -r $R/tau2-bench/src $R/tmp_zip/src
find $R/tmp_zip/src -name __pycache__ -prune -exec rm -rf {} +
$R/.venv/bin/python $R/probe/patch_backend_zip.py $R/tmp_zip/src/tau2/agent/jlens_backend.py || exit 1
diff -r -q -x __pycache__ $R/tau2-bench/src $R/tmp_zip/src
diff -u $R/tau2-bench/src/tau2/agent/jlens_backend.py $R/tmp_zip/src/tau2/agent/jlens_backend.py > $R/probe/logs/zipfix.diff
echo "diff lines $(wc -l < $R/probe/logs/zipfix.diff)"
cd $R/tau2-bench
PYTHONPATH=$R/tmp_zip/src nice -n 10 $R/.venv/bin/python $R/probe/test_zipfix.py > $R/probe/logs/test_zipfix.log 2>&1
echo "test_zipfix rc $?"
for tree in live tmp_zip; do
  if [ $tree = live ]; then pp=; else pp=$R/tmp_zip/src; fi
  PYTHONPATH=$pp nice -n 10 timeout 900 $R/.venv/bin/python -m pytest -q -p no:cacheprovider \
    tests/test_jlens_backend.py tests/test_jlens_agent.py > $R/probe/logs/pytest_zip_$tree.log 2>&1
  echo "pytest $tree rc $? : $(tail -1 $R/probe/logs/pytest_zip_$tree.log)"
done
PYTHONPATH=$R/tmp_zip/src $R/.venv/bin/python -c "import tau2.agent.jlens_backend as b; print('tmp tree module', b.__file__)" 2>&1 | tail -1
echo PREP_ZIP_DONE
