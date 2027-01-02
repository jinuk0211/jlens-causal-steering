#!/bin/bash
# box 30814: when both 4B lanes are done, sampling round 2 on both cards
cd /home/project-b/LJW/cptn_1224 || exit 1; exec 9> chain2.lock; flock -n 9 || exit 1
until [ -e am_fill_q4/write_g0.ok ] && [ -e am_fill_q4/write_g1.ok ]; do [ -e STOP_FILL ] && exit 0; grep -q FAILED fill4.log && { echo "$(date '+%F %T') chain2: 4B failed" >> fill4.log; exit 1; }; sleep 10; done
sleep 8; echo "$(date '+%F %T') chain2: round 2" >> fill4.log
bash fork9.sh 2 > qlog/fork9.log 2>&1; echo "$(date '+%F %T') chain2: rc=$?" >> fill4.log
