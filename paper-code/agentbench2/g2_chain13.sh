#!/bin/bash
# GPU 2: T9q worker q2 after the T9p worker p5
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9p_DONE_p5 ]; do sleep 30; done
bash t9d_worker.sh t9q 2 q2 14012 6 8
