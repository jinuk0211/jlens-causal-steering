#!/bin/bash
# T9f worker on GPU 2 after both T9e workers there have finished
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9e_DONE_e0 ] && [ -f ne/steer_am/t9e_DONE_e4 ]; do sleep 30; done
bash t9d_worker.sh t9f 2 f0 6000 8 12
