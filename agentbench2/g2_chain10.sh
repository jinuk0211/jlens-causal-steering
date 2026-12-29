#!/bin/bash
# GPU 2: T9p worker p4 after the T9n worker n0
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9n_DONE_n0 ]; do sleep 30; done
bash t9d_worker.sh t9p 2 p4 13006 1 7
