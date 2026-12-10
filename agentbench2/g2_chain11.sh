#!/bin/bash
# GPU 2: T9p worker p5 after p2
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9p_DONE_p2 ]; do sleep 30; done
bash t9d_worker.sh t9p 2 p5 13007 1 7
