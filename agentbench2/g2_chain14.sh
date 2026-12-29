#!/bin/bash
# GPU 2: T9q replication seeds after the t9d3 worker g0g
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_am/t9d3_DONE_g0g ]; do sleep 20; done
bash t9d_worker.sh t9q 2 q3 14018 6 8
