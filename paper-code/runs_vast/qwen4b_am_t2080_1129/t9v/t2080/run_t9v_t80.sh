#!/bin/bash
# T9v V4 on the 2080 Ti box: the same units (act + forksel are deterministic; compare the units md5 with the A4000 box), index mod 5 = 4.
# bash run_t9v_t80.sh            start
# bash run_t9v_t80.sh report     V4 rows of this box
cd /home/project-b/LJW/agentbench2/ana
. /workspace/cross_env.sh
if [ "$1" = report ]; then $PYX -u ab_t9v.py report; exit; fi
md5sum -c t9v_md5_t80.txt || { echo "data md5 mismatch"; exit 1; }
[ -n "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ] && { echo "the GPU of this box is in use; not starting"; exit 1; }
[ -e ne/t9v_act.json ] || $PYX -u ab_t9v.py act > logs/t9v_act.log 2>&1 || { tail -5 logs/t9v_act.log; exit 1; }
[ -e ne/steer_am/t9v4_units.json ] || $PYX -u ab_t9v.py forksel > logs/t9v_forksel.log 2>&1 || { tail -5 logs/t9v_forksel.log; exit 1; }
echo "units md5 (must equal the A4000's): $(md5sum < ne/steer_am/t9v4_units.json)"
setsid -f nohup bash t9v_worker.sh 0 t80 4/5 t2080 > /dev/null 2>&1 < /dev/null
echo "$(date '+%F %T') T9v V4 started on the 2080 Ti" >> logs/r3_vast_g0.log
echo "started; logs/t9v4_t80.log"
