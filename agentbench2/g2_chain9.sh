#!/bin/bash
# GPU 2: T9p worker p2 after the t9d2 worker g0d
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9d2_DONE_g0d ]; do sleep 30; done
bash t9d_worker.sh t9p 2 p2 13002 2 7
