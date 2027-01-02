#!/bin/bash
# resume.sh SETFOLD : go on with H1024, R71, R72 of this set fold; finished rows are kept, claims of tasks without a good row are freed. Starts nothing if the GPUs or old lanes are busy
W=/workspace/g4call; SF=$1; R=/home/project-b/LJW/uni/ab/ana/pb/runs; cd $W
ps -eo args | grep -qE '^bash (/workspace/g4call/)?(lane|faster|then)[.]sh|arr_serve[.]py|pb_run[.]py' && { echo "NOT STARTED: a lane or server is still running"; exit 1; }
for m in $(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits); do [ $m -gt 1000 ] && { echo "NOT STARTED: GPU memory in use ($m MiB)"; exit 1; }; done
for A in H1024 R71 R72; do ID=g4call_${A}_s$SF; mkdir -p claim/$ID; $(cat VENV_PATH)/bin/python - $W/claim/$ID $R/${ID}_g0.jsonl $R/${ID}_g1.jsonl <<'P'
import json, os, sys
ok = set()
for f in sys.argv[2:]:
    if os.path.exists(f):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r: ok.add(r["pb"]["task"])
have = set(os.listdir(sys.argv[1])); free = have - ok
for t in free: os.rmdir(os.path.join(sys.argv[1], t))
for t in ok - have: os.mkdir(os.path.join(sys.argv[1], t))
print(os.path.basename(sys.argv[1]), "good rows", len(ok), "claims freed", len(free))
P
done
rm -f STOP; export NS=${NS:-16} WK=${WK:-16}
for G in 0 1; do setsid nohup bash lane.sh $G H1024:$SF R71:$SF R72:$SF > /dev/null 2>&1 < /dev/null & done
echo "$(date '+%F %T') resumed set fold $SF" >> logs/lane.log; echo started
