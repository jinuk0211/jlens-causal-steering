import glob
import gzip
import json
import os
import sys

R = "C:/Users/h/Documents/ChatGPT/vlm interpretability/work/agentbench2-research"
FR = R + "/pbfail1215/full_rows"
ARCH = "D:/ljw-server-archive/vast13319-20261208/pbq/ana/pb/runs"
Q9PB = R + "/rest1208/q9rows_pb"
OUT = sys.argv[1]
keep = set(open(FR + "/list_s0.txt").read().split()) | set(open(FR + "/list_s1.txt").read().split())
REFS = {
    "q4_base_E20": [FR + "/q4/base_a6000.jsonl"],
    "q4_rH_s0nm64fr": [FR + "/q4/s0nm64fr_rH1024_s*_a6000.jsonl"],
    "q4_H_E20_s0nm64f": [FR + "/q4/s0nm64f_H1024_s*_a6000.jsonl"],
    "g4_base": [FR + "/g4/base_a6000_f*.jsonl"],
    "g4_rH_s0vs256": [FR + "/g4/s0vs256_rH1024_s*_a6000.jsonl"],
    "g4_H_s0vg": [FR + "/g4/s0vg_H1024_s*_a6000.jsonl"],
    "q9_base_rest1208": [ARCH + "/q9f_base_*.jsonl", ARCH + "/q9g_base_*.jsonl", Q9PB + "/q9pb*_base_*.jsonl"],
    "q9_rH72_rest1208": [ARCH + "/q9f_rH1024_*.jsonl", ARCH + "/q9g_rH1024_*.jsonl", Q9PB + "/q9pb*_rH1024_*.jsonl"],
    "q9_H_E18_rest1208": [ARCH + "/q9f_H1024_*.jsonl", ARCH + "/q9g_H1024_*.jsonl", Q9PB + "/q9pb*_H1024_*.jsonl"],
}
os.makedirs(OUT, exist_ok=True)
for name, pats in REFS.items():
    rows, src = {}, []
    for p in pats:
        for f in sorted(glob.glob(p)):
            src.append(os.path.basename(f))
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                t = r["pb"]["task"]
                if t not in keep:
                    continue
                if "error" in r:
                    rows.setdefault(t, r)
                    continue
                if t in rows and "error" not in rows[t]:
                    continue
                rows[t] = r
    with gzip.open(os.path.join(OUT, f"{name}.jsonl.gz"), "wt", encoding="utf-8", newline="\n") as fh:
        for t in sorted(rows):
            fh.write(json.dumps(rows[t], ensure_ascii=False) + "\n")
    clean = sum("error" not in r for r in rows.values())
    print(f"{name}: {len(rows)} tasks ({clean} clean) from {len(src)} files: {', '.join(src)}")
