#!/bin/bash
# rest1208 B: 9B PB full episodes. Pull project-b q9pb rows (md5) to D:\ljw-server-archive\q9pb-20261208, merge with the
# 13319 archive rows (q9f_/q9g_), run the E20 gate (pbs_gate.py: base vs H1024, H1024 vs rH1024 seed 72 post hoc) and a
# per-platform breakdown.  Usage: bash q9_final.sh [dry]   (dry: no archive copy, gate on whatever rows exist)
set -u
AB="/c/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
S="C:/Users/h/AppData/Local/Temp/claude/36145b4db1347ff5/4d553af7-aca7-470d-8633-f817d1bd5027/scratchpad"
PY="/c/Users/h/Documents/ChatGPT/vlm interpretability/neuron-explorer/.venv/Scripts/python.exe"
ARC=/d/ljw-server-archive/q9pb-20261208
A13=/d/ljw-server-archive/vast13319-20261208/pbq/ana/pb/runs
G="$AB/rest1208/q9gate"
RB=/home/project-b/LJW/agentbench2/rest1208/q9pb
mkdir -p "$ARC" "$G/runs"
if [ "${1:-}" = dry ]; then
  SRC="$G/dry_pb"; mkdir -p "$SRC"; rm -f "$SRC"/*.jsonl
  bash "$S/rcp.sh" "project-b@<project-b-ip>:$RB/ana/pb/runs/q9pb*_*.jsonl" "$SRC/" || exit 1
else
  timeout 300 bash "$S/rx.sh" "cd $RB && tar czf /home/project-b/LJW/agentbench2/rest1208/q9pb_rows.tgz ana/pb/runs/q9pb*_*.jsonl lane_q9pb*.log q9pb*_lane.sh p3_*.txt to_pb*.txt && md5sum /home/project-b/LJW/agentbench2/rest1208/q9pb_rows.tgz && cd ana/pb/runs && md5sum q9pb*_*.jsonl" > "$ARC/md5_remote.txt" || exit 1
  bash "$S/rcp.sh" project-b@<project-b-ip>:/home/project-b/LJW/agentbench2/rest1208/q9pb_rows.tgz "$ARC/" || exit 1
  want=$(head -1 "$ARC/md5_remote.txt" | cut -d' ' -f1); got=$(md5sum "$ARC/q9pb_rows.tgz" | cut -d' ' -f1)
  [ "$want" = "$got" ] || { echo "MD5 MISMATCH tgz $want $got"; exit 1; }
  (cd "$ARC" && tar xzf q9pb_rows.tgz --force-local)
  (cd "$ARC/ana/pb/runs" && tail -n +2 "$ARC/md5_remote.txt" | md5sum -c --quiet) || { echo "MD5 MISMATCH rows"; exit 1; }
  echo "archive ok: $ARC ($(ls "$ARC/ana/pb/runs" | wc -l) row files)"
  SRC="$ARC/ana/pb/runs"
fi
rm -f "$G/runs"/*.jsonl
cat "$A13"/q9*_base_*.jsonl "$SRC"/q9pb*_base_*.jsonl > "$G/runs/base_q9all.jsonl"
cat "$A13"/q9*_H1024_*.jsonl "$SRC"/q9pb*_H1024_*.jsonl > "$G/runs/q9all_H1024_s.jsonl"
cat "$A13"/q9*_rH1024_*.jsonl "$SRC"/q9pb*_rH1024_*.jsonl > "$G/runs/q9all_rH1024_s.jsonl"
cd "$G" && PB_DIR="$G" PYTHONPATH="$AB/code" "$PY" pbs_gate.py q9all
PYTHONPATH="$AB/code" "$PY" - "$A13" "$SRC" <<'EOF'
import glob, json, os, sys
plat = {}
for d, tag in ((sys.argv[1], "3090"), (sys.argv[2], None)):
    for f in glob.glob(os.path.join(d, "*.jsonl")):
        b = os.path.basename(f)
        arm = "rH1024" if "_rH1024_" in b else "H1024" if "_H1024_" in b else "base"
        g = b.rsplit("_g", 1)[-1].split(".")[0] if "_g" in b else ""
        t = tag or ("A6000" if g in ("3", "4", "5") else "A5000")
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if "error" not in r:
                plat[(arm, r["pb"]["task"])] = t
from collections import Counter
c = Counter()
tasks = {t for a, t in plat if a == "base"} & {t for a, t in plat if a == "H1024"} & {t for a, t in plat if a == "rH1024"}
for t in tasks:
    c[(plat[("base", t)], plat[("H1024", t)], plat[("rH1024", t)])] += 1
print("platform (base, H, rH) on tasks with all three arms:")
for k, v in sorted(c.items(), key=lambda x: -x[1]):
    print(" ", k, v)
EOF
