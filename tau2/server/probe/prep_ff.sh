#!/bin/bash
# FF prep (CPU part): tmp_ff/src = live tau2-bench/src + probe/patch_backend_ff.py (option F for official SADI/CAST/ITI),
# diff -> probe/logs/ff_backend.diff, pytest backend+agent on the tmp tree -> probe/logs/pytest_ff.log.  Live untouched.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$R/tau2-bench/data
rm -rf $R/tmp_ff && mkdir -p $R/tmp_ff
cp -r $R/tau2-bench/src $R/tmp_ff/src
find $R/tmp_ff/src -name __pycache__ -type d -prune -exec rm -rf {} +
$R/.venv/bin/python $R/probe/patch_backend_ff.py $R/tmp_ff/src/tau2/agent/jlens_backend.py || { echo PATCH_FAILED; exit 1; }
diff -u $R/tau2-bench/src/tau2/agent/jlens_backend.py $R/tmp_ff/src/tau2/agent/jlens_backend.py > $R/probe/logs/ff_backend.diff
echo "diff lines $(wc -l < $R/probe/logs/ff_backend.diff); other files differ: $(diff -r -q -x __pycache__ $R/tau2-bench/src $R/tmp_ff/src | grep -vc jlens_backend.py)"
cd $R/tau2-bench
PYTHONPATH=$R/tmp_ff/src $R/.venv/bin/python -m pytest -q -x tests/test_jlens_backend.py tests/test_jlens_agent.py > $R/probe/logs/pytest_ff.log 2>&1
tail -1 $R/probe/logs/pytest_ff.log
