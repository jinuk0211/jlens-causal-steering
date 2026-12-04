#!/bin/bash
cd /home/project-b/LJW/tau2-steer/probe/circuit
A=$(pgrep -f "python -u c0_graph.py" | head -1)
while ! grep -q C0A_DONE logs/c0a_full.log; do
  if ! kill -0 2661076 2>/dev/null; then echo "$(date +%T) C0a process gone without C0A_DONE; not starting C0b" >> logs/after_c0a.log; exit 1; fi
  sleep 30
done
echo "$(date +%T) C0a done; starting C0b" >> logs/after_c0a.log
./run_c0.sh c0_prune.py > logs/c0b_full.log 2>&1
echo "$(date +%T) C0b exit $?" >> logs/after_c0a.log
