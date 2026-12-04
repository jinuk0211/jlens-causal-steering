#!/bin/bash
# errguard prep: tmp_eg = copy of the live src + tests; the uploaded backend/test (probe/eg_upload/) replace
# jlens_backend.py and test_jlens_vocab_trigger.py; CPU tests; pool copy patched in tmp_eg/pooleg (dry-run).
set -uo pipefail
R=/home/project-b/LJW/tau2-steer
T=$R/tau2-bench
E=$R/tmp_eg
rm -rf $E && mkdir -p $E/tests $E/pooleg
cp -r $T/src $E/src
tr -d '\r' < $R/probe/eg_upload/jlens_backend.py > $E/src/tau2/agent/jlens_backend.py
tr -d '\r' < $R/probe/eg_upload/test_jlens_vocab_trigger.py > $E/tests/test_jlens_vocab_trigger.py
find $E/src -name __pycache__ -prune -exec rm -rf {} +
echo "== src diff vs live:"; diff -rq -x __pycache__ $T/src $E/src
echo "== backend diff vs live:"; diff $T/src/tau2/agent/jlens_backend.py $E/src/tau2/agent/jlens_backend.py
cp $R/pilot/pool.py $E/pooleg/pool.py
$R/.venv/bin/python $R/probe/patch_pool_errguard.py $E/pooleg/pool.py
echo "== pool diff vs live:"; diff $R/pilot/pool.py $E/pooleg/pool.py
cd $E && CUDA_VISIBLE_DEVICES= PYTHONPATH=$E/src $R/.venv-test/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_jlens_vocab_trigger.py > $R/probe/logs/tmp_eg_tests.log 2>&1
echo "pytest rc $?"; tail -3 $R/probe/logs/tmp_eg_tests.log
cd $E/pooleg && PYTHONPATH=$E/src $R/.venv/bin/python -c "
import pool
for c in ('errguard_s3', 'd7c10_s3', 'd7obs_s3'):
    print(c, pool.intervention(c), pool.state(c) if hasattr(pool, 'state') else '')
print(pool.tau2_argv('airline', '21', 'errguard_s3'))
" 2>&1 | cut -c1-700
echo PREP_EG_DONE
