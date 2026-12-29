#!/bin/bash
# GPU 2: the third T9g stage-2 worker after the T9f worker f0
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9f_DONE_f0 ]; do sleep 30; done
bash t9d_worker.sh t9g2 2 g2c 7116 8 8
