#!/bin/bash
# T9v on the A4000 box (PLAN.md 11-27 21:3x): V1-V3 on CPU, V4 on GPUs 0-3 (units with index mod 5 in 0-3; the 2080 Ti takes 4).
# bash run_t9v_a4.sh            start everything (refuses while any GPU of this box has a process)
# bash run_t9v_a4.sh report     summary of whatever is finished
cd /home/project-b/LJW/agentbench2/ana
. /workspace/cross_env.sh
if [ "$1" = report ]; then $PYX -u ab_t9v.py report; exit; fi
md5sum -c t9v_md5.txt || { echo "data md5 mismatch"; exit 1; }
[ -n "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ] && { echo "a GPU of this box is in use; not starting"; nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader; exit 1; }
[ -e ne/t9v_act.json ] || $PYX -u ab_t9v.py act > logs/t9v_act.log 2>&1 || { tail -5 logs/t9v_act.log; exit 1; }
[ -e ne/steer_am/t9v4_units.json ] || $PYX -u ab_t9v.py forksel > logs/t9v_forksel.log 2>&1 || { tail -5 logs/t9v_forksel.log; exit 1; }
echo "units md5 (must equal the 2080 Ti's): $(md5sum < ne/steer_am/t9v4_units.json)"
for g in 0 1 2 3; do setsid -f nohup bash t9v_worker.sh $g a4g$g 0,1,2,3/5 a4000 > /dev/null 2>&1 < /dev/null; done
for m in perm probe text; do
  [ -e ne/t9v_$m.json ] || setsid -f nohup env OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=6 MKL_NUM_THREADS=6 bash -c "$PYX -u ab_t9v.py $m > logs/t9v_$m.log 2>&1; echo rc=\$? >> logs/t9v_$m.log" > /dev/null 2>&1 < /dev/null
done
echo "$(date '+%F %T') T9v started on the A4000 box: V1-V3 CPU, V4 GPUs 0-3" >> logs/r3_vast_g0.log
echo "started; logs/t9v_{act,forksel,perm,probe,text}.log, logs/t9v4_a4g{0..3}.log"
