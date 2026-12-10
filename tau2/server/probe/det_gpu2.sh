#!/bin/bash
# Targeted cross-GPU check on the smoke divergence: h3_detect (GPU 5) turn 4 input vs h3_iti (GPU 2) turn 4 input, same ids.
R=/home/project-b/LJW/tau2-steer
source $R/env.sh
export CUDA_DEVICE_ORDER=PCI_BUS_ID
T=$R/tau2-bench/data/jlens-telemetry/pilot_smoke_h3/airline
export DET_PROMPTS="$(ls $T/h3_detect/*.jsonl):4,$(ls $T/h3_iti/*.jsonl):4"
mkdir -p $R/probe/det_gpu2
cd $R/tau2-bench
for tag in g5a g5b g2a g2b; do
  CUDA_VISIBLE_DEVICES=${tag:1:1} TAU2_DATA_DIR=$R/tau2-bench/data nice -n 5 $R/.venv/bin/python $R/probe/det_gpu2.py $tag > $R/probe/logs/det_gpu2_$tag.log 2>&1 &
  sleep 3
done
wait
grep -h "^g" $R/probe/logs/det_gpu2_g*.log
$R/.venv/bin/python - <<'PY'
import json, glob
runs = {p.split("/")[-1][:-5]: json.load(open(p)) for p in sorted(glob.glob("/home/project-b/LJW/tau2-steer/probe/det_gpu2/*.json"))}
for i in range(2):
    seqs = {t: r["rows"][i]["ids"] for t, r in runs.items()}
    seqs["orig"] = next(iter(runs.values()))["rows"][i]["orig_ids"]
    print(i, next(iter(runs.values()))["rows"][i]["file"], {t: len(s) for t, s in seqs.items()},
          "groups:", sorted({tuple(s) for s in seqs.values()}.__len__() for _ in [0]))
    keys = list(seqs)
    for a in keys:
        print("   ", a, [b for b in keys if seqs[b] == seqs[a]])
PY
echo DET2_DONE
