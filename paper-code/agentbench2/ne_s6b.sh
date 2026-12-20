#!/bin/bash
# T6b round 2 on GPU 2 after the clean-prompt run s6ac has finished.
cd /home/project-b/LJW/agentbench2/ana
until [ -f ne/steer_dojo/s6ac_DONE_g2 ]; do sleep 30; done
AB_NREF=41 AB_ROWS_SUFFIX=_g2 AB_STEER_ROWS=9 bash ne_one.sh 2 ne_steer_s6b steer dojo s6b
