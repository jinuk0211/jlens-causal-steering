#!/bin/bash
# exploratory X5-X7 (OVERNIGHT.md): dojo x5 x6 on GPU 0 after the g0 chain (transfer) ends; AM x7 on GPU 0 (2) and GPU 2 (1) after x3.
cd /home/project-b/LJW/agentbench2/ana
( until grep -q SRCH_G0_DONE logs/srch_g0.log; do [ -f SRCH_STOP ] && exit 0; sleep 60; done; bash srch_x.sh dojo 0v 0 24 x5 x6 ) &
( until [ -f search/am/x3_DONE ]; do [ -f SRCH_STOP ] && exit 0; sleep 60; done; sleep 30
  bash srch_x.sh am 2w 2 24 x7 & bash srch_x.sh am 0w 0 32 x7 & sleep 150; bash srch_x.sh am 0u 0 32 x7 & wait ) &
wait
