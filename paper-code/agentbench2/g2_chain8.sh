#!/bin/bash
# GPU 2: T9n worker n0 after the T9m worker m1
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9m_DONE_m1 ]; do sleep 30; done
bash t9d_worker.sh t9n 2 n0 12000 4 5
