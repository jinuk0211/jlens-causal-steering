#!/bin/bash
source /home/project-b/LJW/tau2-steer/probe/jcascade/jc_env.sh
cd $J
JC_SMOKE=1 JC_OUTSUB=out/explore_smoke JC_PHASE=gen JC_CFGS=PF_pc,TH_free,O_desc,O_userhuman nice -n 5 $PYV -u stage2b_regen.py
