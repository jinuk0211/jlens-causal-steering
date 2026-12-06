#!/bin/bash
# setup.sh would download the model a second time into the HF cache; dl_model.sh already does it. Kill that step when it starts.
while true; do
  p=$(pgrep -f "^/workspace/.venv/bin/python -$")
  if [ -n "$p" ]; then
    if grep -q "^VERS" /workspace/pos/logs/setup2.log; then kill $p; echo "$(date +%T) killed snapshot step $p"; exit 0; fi
  fi
  grep -q "SETUP_DONE\|^error" /workspace/pos/logs/setup2.log && { echo "setup ended"; exit 0; }
  sleep 5
done
