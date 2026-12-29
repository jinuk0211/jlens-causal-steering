#!/bin/bash
# exploratory lanes (OVERNIGHT.md X1-X3): GPU 2 runs dojo x1 x2 then AM x3; GPU 0 runs one dojo x worker and two AM x3 workers.
cd /home/project-b/LJW/agentbench2/ana
(bash srch_x.sh dojo 2x 2 24 x1 x2; bash srch_x.sh am 2y 2 24 x3) &
bash srch_x.sh dojo 0x 0 24 x1 x2 &
bash srch_x.sh am 0y 0 32 x3 &
sleep 150
bash srch_x.sh am 0z 0 32 x3 &
wait
