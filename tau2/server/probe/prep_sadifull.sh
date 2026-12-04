#!/bin/bash
# Option F prep (CPU): tmp_sadifull/src = live tau2-bench/src + probe/patch_backend_sadifull.py (live untouched),
# diff -> probe/logs/sadifull.diff, pytest backend+agent on the tmp tree -> probe/logs/pytest_sadifull.log.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES= TAU2_DATA_DIR=$R/tau2-bench/data
rm -rf $R/tmp_sadifull && mkdir -p $R/tmp_sadifull
cp -r $R/tau2-bench/src $R/tmp_sadifull/src
find $R/tmp_sadifull/src -name __pycache__ -type d -prune -exec rm -rf {} +
$R/.venv/bin/python $R/probe/patch_backend_sadifull.py $R/tmp_sadifull/src/tau2/agent/jlens_backend.py || { echo PATCH_FAILED; exit 1; }
diff -u $R/tau2-bench/src/tau2/agent/jlens_backend.py $R/tmp_sadifull/src/tau2/agent/jlens_backend.py > $R/probe/logs/sadifull.diff
echo "diff lines $(wc -l < $R/probe/logs/sadifull.diff); other files differ: $(diff -r -q -x __pycache__ $R/tau2-bench/src $R/tmp_sadifull/src | grep -vc jlens_backend.py)"
cd $R/tau2-bench
PYTHONPATH=$R/tmp_sadifull/src $R/.venv/bin/python -m pytest -q -x tests/test_jlens_backend.py tests/test_jlens_agent.py > $R/probe/logs/pytest_sadifull.log 2>&1
tail -2 $R/probe/logs/pytest_sadifull.log
PYTHONPATH=$R/tmp_sadifull/src $R/.venv/bin/python -c "import tau2.agent.jlens_backend as jb; print(jb.__file__)" 2>&1 | tail -1
