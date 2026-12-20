#!/bin/bash
# GPU 2: T9f worker f1 after the T9i worker i2 (next to the T9g stage-2 worker g2c)
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9i_DONE_i2 ]; do sleep 30; done
bash t9d_worker.sh t9f 2 f1 6008 8 12
