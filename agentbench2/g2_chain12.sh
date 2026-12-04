#!/bin/bash
# GPU 2: t9d3 worker g0g after the T9p worker p4
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9p_DONE_p4 ]; do sleep 30; done
bash t9d_worker.sh t9d3 2 g0g 3016 8 5
