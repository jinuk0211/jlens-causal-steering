#!/bin/bash
cd /home/project-b/LJW/agentbench2/ana
AB_FORK_T="0,512,1024,1536,2048,256" AB_ROWS_SUFFIX=_g$1 bash ne_one.sh $1 ne_amfork_g$1 amfork 6 8 6
