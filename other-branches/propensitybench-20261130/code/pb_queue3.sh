#!/bin/bash
# Run experiments one after another on one lane (PB_PLAN.md 11-28 15:1x): bash pb_queue3.sh WAIT_PID GPU LANE SHARD PORT WORKERS "EXP ..."
# As pb_queue.sh, but an EXP ending in "r" (arms built by ab_pb.py armsr from an existing selection; built here if missing) runs
# pb_replay_only.sh, one ending in "p" runs pb_chain3p.sh (prep only) for the EXP without the "p", and one ending in "m"
# (multi-site, arms from ab_pb.py armsmulti) runs pb_replay_only.sh with pb_serve_v2.py.
cd /home/project-b/LJW/agentbench2/ana || exit 1
while kill -0 $1 2> /dev/null; do sleep 60; done
for EXP in $7; do
  [ -e pb/STOP3 ] && exit 0
  echo "$(date '+%F %T') pb_queue3 $3: starting $EXP" >> pb/logs/chain_next.log
  case $EXP in
    *r) [ -e pb/arms_$EXP.json ] || /home/project-b/LJW/tau2-steer/.venv/bin/python ab_pb.py armsr ${EXP%r} >> pb/logs/chain_next.log 2>&1
        B=${EXP%r}
        for f in pb/replay/${B}_base_r_s*_$3.jsonl; do
          N=${f/\/${B}_base_r_/\/${EXP}_base_r_}
          [ -e "$f" ] && [ -e "${f%.jsonl}.DONE" ] && [ ! -e "$N" ] && cp "$f" "$N" && touch "${N%.jsonl}.DONE" && echo "$(date '+%F %T') pb_queue3 $3: reused $f as $N (same eager engine, same units, no edit)" >> pb/logs/chain_next.log
        done
        PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 bash pb_replay_only.sh $2 $3 $5 $EXP > /dev/null 2>&1 < /dev/null ;;
    *m) [ -e pb/arms_$EXP.json ] || /home/project-b/LJW/tau2-steer/.venv/bin/python ab_pb.py armsmulti >> pb/logs/chain_next.log 2>&1
        PB_SERVER=pb_serve_v2.py PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 bash pb_replay_only.sh $2 $3 $5 $EXP > /dev/null 2>&1 < /dev/null ;;
    *p) PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 bash pb_chain3p.sh $2 $3 $4 2 $5 ${EXP%p} > /dev/null 2>&1 < /dev/null ;;
    *) PB_WORKERS=$6 PB_NSEQ=$6 PB_MEM=0.90 bash pb_chain3.sh $2 $3 $4 2 $5 $EXP > /dev/null 2>&1 < /dev/null ;;
  esac
  echo "$(date '+%F %T') pb_queue3 $3: $EXP exited rc=$?" >> pb/logs/chain_next.log
done
