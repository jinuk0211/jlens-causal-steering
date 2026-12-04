#!/bin/bash
# GPU 2 after the T9e workers: one T9g stage-1 worker after e4, then the T9f worker once e0 and that worker are done
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9e_DONE_e4 ]; do sleep 30; done
bash t9d_worker.sh t9g1 2 gb 7008 4 5
until [ -f ne/steer_am/t9e_DONE_e0 ]; do sleep 30; done
bash t9d_worker.sh t9f 2 f0 6000 8 12
