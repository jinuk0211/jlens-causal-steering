#!/bin/bash
# GPU 2: T9m worker m1 after the T9g stage-2 worker g2c
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9g2_DONE_g2c ]; do sleep 30; done
bash t9d_worker.sh t9m 2 m1 11000 16 8
