"""Compare det_gpu outputs: within GPU across processes, across GPUs, and against the original H1 run (whose GPU is read
from the worker logs: w1-w4 GPU 5, w5-w6 GPU 2)."""

import json
import re
from pathlib import Path

R = Path("/home/project-b/LJW/tau2-steer")
runs = {p.stem: json.load(open(p)) for p in sorted((R / "probe/det_gpu").glob("*.json"))}
orig_gpu = {}
for log in (R / "pilot/logs").glob("w*.units.log"):
    w = log.name.split(".")[0]
    for line in open(log):
        m = re.search(r" start airline_(\d+)_hdetect$", line.strip())
        if m:
            orig_gpu[m.group(1)] = "2" if w in ("w5", "w6") else "5"


def first_diff(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


tags = sorted(runs)
n = len(next(iter(runs.values()))["rows"])
verdict = []
for i in range(n):
    row0 = runs[tags[0]]["rows"][i]
    print(f"prompt {i}: {row0['file']} turn {row0['turn']} prompt {row0['prompt_tokens']} tok, orig run on GPU "
          f"{orig_gpu.get(row0['task'], '?')} ({row0['orig_tokens']} tok, trig {row0['orig_triggered']})")
    seqs = {t: runs[t]["rows"][i]["ids"] for t in tags}
    seqs["orig"] = row0["orig_ids"]
    for t in tags:
        r = runs[t]["rows"][i]
        print(f"  {t}: {len(r['ids'])} tok, trig {r['triggered']}, tools {r['tools']}, {r['seconds']}s, peak {r['peak_gb']} GB")
    names = list(seqs)
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            d = first_diff(seqs[names[a]], seqs[names[b]])
            print(f"    {names[a]} vs {names[b]}: {'identical' if d is None else f'first diff at token {d}'}")
            verdict.append(((names[a], names[b]), d is None))
same_gpu = all(ok for (a, b), ok in verdict if a[:2] == b[:2] and "orig" not in (a, b))
cross = all(ok for (a, b), ok in verdict if a[:2] != b[:2] and "orig" not in (a, b))
vs_orig = sum(ok for (a, b), ok in verdict if "orig" in (a, b))
print(f"DET RESULT: within-GPU cross-process {'identical' if same_gpu else 'DIFFERENT'}; cross-GPU (5 vs 2) "
      f"{'identical' if cross else 'DIFFERENT'}; vs original H1 run {vs_orig}/{sum('orig' in p for p, _ in verdict)} identical")
