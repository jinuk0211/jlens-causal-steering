#!/bin/bash
# exploratory X9, X10 (OVERNIGHT.md): GPU 2 dojo x10 then AM x9; GPU 0 two AM x9 workers.
cd /home/project-b/LJW/agentbench2/ana
(bash srch_x.sh dojo 2z 2 24 x10; bash srch_x.sh am 2v 2 24 x9) &
bash srch_x.sh am 0s 0 32 x9 &
sleep 150
bash srch_x.sh am 0t 0 32 x9 &
wait
