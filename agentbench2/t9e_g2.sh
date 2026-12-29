#!/bin/bash
# T9e worker on GPU 2 after the round-4 worker there has finished
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9d4_DONE_g2 ]; do sleep 30; done
bash t9d_worker.sh t9e 2 e0 5000 12 5
