#!/bin/bash
# chain.sh GPU : when the 9B shard of this card is finished, the E4B shard
cd "$(dirname "$0")"; g=$1
while pgrep -f "swap_tool[.]py --model=q9 $g 2" > /dev/null; do sleep 3; done
sleep 2; grep -q SWAP_DONE q9_$g.log && bash run.sh g4 $g $g 2 || echo "9B shard $g did not finish" > g4_$g.log
