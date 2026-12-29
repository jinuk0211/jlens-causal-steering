#!/bin/bash
# pbfail1215: hand the 4B folds to claim-shared lanes (pf_q4c.sh) once a GPU frees up (both E4B folds done, or a 9B lane on GPU 0 / 3
# exited). Stops only this session's lanes, by the PIDs in full/lane_<G>_<S>.pid and their descendants: the two 4B lanes (4.0, 5.0;
# their in-flight tasks have no row and are rerun) and an E4B lane only if it is waiting (no python under it). Tasks with a clean row
# in the old 4B outputs are claimed first. Then q4c lanes on GPU 4 and 5 (two each), and on GPU 0 / 3 (two each) after its 9B lane
# exits, while 4B tasks are unclaimed. Log full/logs/full.log. Stop: touch pbfail1215/full/STOP.
B=/home/project-b/LJW/agentbench2
U=$B/pbfail1215
F=$U/full
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
say() { echo "$(date '+%F %T') q4switch: $*" >> $F/logs/full.log; }
alive() { [ -e $F/lane_$1.pid ] && kill -0 $(cat $F/lane_$1.pid) 2> /dev/null; }
desc() { local c; for c in $(ps -o pid= --ppid $1); do desc $c; done; echo $1; }
has_python() { local p; for p in $(desc $1); do [ "$p" != "$1" ] && ps -o comm= -p $p | grep -q python && return 0; done; return 1; }
G4D() { [ -e $B/pbg/ana/pbf/runs/s0fp256g4_H1024_s0_a6000.full.DONE ] && [ -e $B/pbg/ana/pbf/runs/s0fp256g4_H1024_s1_a6000.full.DONE ]; }
unclaimed4() { local n=0 s t; for s in 0 1; do for t in $(cat $F/list_s$s.txt); do [ -d $F/claim4/s$s/$t ] || n=$((n + 1)); done; done; echo $n; }
launch() { cd $U; nohup setsid bash pf_q4c.sh $1 $2 > /dev/null 2>&1 < /dev/null & echo $! > $F/q4c_$1_$2.pid; say "q4c lane $1.$2 pid $!"; sleep 3; }

say "watch start (pid $$)"
until G4D || ! alive 0_0 || ! alive 3_0; do [ -e $F/STOP ] && { say STOP; exit 0; }; sleep 60; done
say "switch: E4B done $(G4D && echo yes || echo no), 9B lane 0 $(alive 0_0 && echo alive || echo gone), 9B lane 3 $(alive 3_0 && echo alive || echo gone)"
for l in 4_1 5_1; do
  if alive $l; then
    p=$(cat $F/lane_$l.pid)
    if has_python $p; then say "E4B lane $l busy (python child), left running"; else kill $(desc $p) 2> /dev/null; say "E4B lane $l was waiting, stopped ($p)"; fi
  fi
done
for l in 4_0 5_0; do
  if alive $l; then p=$(cat $F/lane_$l.pid); all=$(desc $p); kill $all 2> /dev/null; say "4B lane $l stopped: $(echo $all | wc -w) pids"; fi
done
sleep 60
for l in 4_0 5_0; do p=$(cat $F/lane_$l.pid); for q in $(desc $p); do kill -0 $q 2> /dev/null && { kill -9 $q 2> /dev/null; say "kill -9 $q"; }; done; done
mkdir -p $F/claim4/s0 $F/claim4/s1
$HPY - $B/ana/pb/runs $F/claim4 <<'PY' >> $F/logs/full.log
import glob, json, os, sys
rdir, cdir = sys.argv[1:3]
for sf in (0, 1):
    ok = set()
    for f in glob.glob(os.path.join(rdir, f"s0fp256xq4_H1024_s{sf}_a6000*.jsonl")):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if "error" not in r:
                ok.add(r["pb"]["task"])
    for t in ok:
        os.makedirs(os.path.join(cdir, f"s{sf}", t), exist_ok=True)
    print(f"q4switch: set fold {sf}: {len(ok)} tasks with a clean row pre-claimed")
PY
for g in 4 5; do launch $g 0; launch $g 1; done
todo="0 3"
while [ -n "$todo" ]; do
  [ -e $F/STOP ] && { say STOP; exit 0; }
  [ "$(unclaimed4)" = 0 ] && { say "no 4B task unclaimed; GPU $todo not needed"; break; }
  left=""
  for g in $todo; do
    if alive ${g}_0; then left="$left $g"; else launch $g 0; launch $g 1; fi
  done
  todo=$(echo $left)
  sleep 60
done
say "watch exit"
