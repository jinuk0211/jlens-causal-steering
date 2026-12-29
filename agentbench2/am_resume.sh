#!/bin/bash
# resume the paused AM hn r1 on GPU 2 after the dojo s6b run has finished
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_dojo/s6b_DONE_g2 ]; do sleep 30; done
bash hn_run.sh am r1 2 g2w2
