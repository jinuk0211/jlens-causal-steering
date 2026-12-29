#!/bin/bash
# GPU 2: t9d2 worker g0d after the T9f worker f1 (7 rows per batch)
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9f_DONE_f1 ]; do sleep 30; done
bash t9d_worker.sh t9d2 2 g0d 2012 12 7
