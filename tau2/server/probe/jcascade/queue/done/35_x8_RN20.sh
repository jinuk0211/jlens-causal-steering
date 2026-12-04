#!/bin/bash
source /home/project-b/LJW/tau2-steer/probe/jcascade/jc_env.sh
cd $J
while [ ! -f out/explore/natdom.pt ]; do sleep 30; done; JC_OUTSUB=out/explore JC_PHASE=gen JC_CFGS=RN20 nice -n 5 $PYV -u stage2b_regen.py
