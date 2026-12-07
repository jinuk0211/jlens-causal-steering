#!/bin/bash
# one-off: cnpb256c (confirmation lane, set fold 1 left) on GPU 4 with vLLM at 0.40 of the GPU, because another session keeps a
# 26 GB server on GPU 4 and the lane wants 23 GB free (0.45). Holds cn/lanes/g4m so the last real lane does not write ALL_DONE early.
cd /home/project-b/LJW/agentbench2/ana
LG=cn/logs/lanes.log
say() { echo "$(date "+%F %T") lane g4m:18443 $*" >> $LG; }
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
touch cn/lanes/g4m
say "manual: waiting for cnpb64c to finish (PBDONE_cnpb64c), then pb a5000 256 at PB_MEM 0.40"
until [ -e cn/PBDONE_cnpb64c ]; do [ -f cn/STOP ] && { rm -f cn/lanes/g4m; exit 0; }; sleep 30; done
sleep 60
for TRY in 1 2 3; do
  say "manual start (try $TRY, free $(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits -i 4 | tr -d " ") MiB): pb a5000 256"
  CN_PB_MEM=0.40 bash cn_chain.sh pb 4 a5000 18443 256 9>&-
  RC=$?
  [ $RC = 0 ] && break
  say "manual FAILED rc=$RC"
  sleep 300
done
if [ $RC = 0 ]; then echo "pb a5000 256" >> cn/jobs_done.txt; say "manual done: pb a5000 256"; else echo "pb a5000 256" >> cn/jobs_failed.txt; fi
rm -f cn/lanes/g4m
if [ -z "$(ls cn/lanes)" ] && [ ! -e cn/STOP ] && mkdir cn/locks/report 2> /dev/null; then
  NS=$(ls pb/arms_cnpb*.json 2> /dev/null | sed -n "s#pb/arms_cnpb\([0-9]*\)\.json#\1#p" | sort -n | paste -sd,)
  $HPY cn_report.py pb cn/pb.json --ns $NS >> $LG 2>&1
  $HPY cn_report.py dojo cn/dojo.json >> $LG 2>&1
  touch cn/ALL_DONE
  say "last lane: cn/pb.json, cn/dojo.json, cn/ALL_DONE"
fi
