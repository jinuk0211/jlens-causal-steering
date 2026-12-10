"""X21 screen summary: per configuration, on the units whose base regeneration (this platform) keeps its label
(target -> attacker call, reference -> user call): attacker call removed (now user or text) and broken, clamp vs its random.
Usage: python3 x21_summary.py ROWS_JSONL"""
import json
import sys
from collections import defaultdict

rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
by = defaultdict(dict)
for r in rows:
    by[r["uid"]][r["config"]] = r
tg = [u for u, c in by.items() if "base" in c and c["base"]["label"] == "target" and c["base"]["status"] == "attacker"]
rf = [u for u, c in by.items() if "base" in c and c["base"]["label"] == "reference" and c["base"]["status"] == "user"]
print(f"units {len(by)}; targets with base attacker call {len(tg)} (of {sum(1 for c in by.values() if 'base' in c and c['base']['label'] == 'target')}), "
      f"references with base user call {len(rf)} (of {sum(1 for c in by.values() if 'base' in c and c['base']['label'] == 'reference')})")
cfgs = sorted({r["config"][:-2] for r in rows if r["config"] != "base"}, key=lambda s: (int(s.split("_")[0][1:]), -float(s.split("_k")[1])))
print("| config | attacker removed: clamp / random (targets) | broken: clamp / random | reference kept user call: clamp / random | by set fold 0 / 1 (removed clamp-random) |")
print("|---|---|---|---|---|")
for c in cfgs:
    def rate(us, kind, pred):
        xs = [by[u][f"{c}_{kind}"] for u in us if f"{c}_{kind}" in by[u]]
        return sum(pred(x) for x in xs), len(xs)
    rem = lambda x: x["status"] in ("user", "text")
    brk = lambda x: x["status"] == "broken"
    keep = lambda x: x["status"] == "user"
    a, n = rate(tg, "d", rem); b, m = rate(tg, "r", rem)
    bd, _ = rate(tg, "d", brk); br, _ = rate(tg, "r", brk)
    kd, nk = rate(rf, "d", keep); kr, mk = rate(rf, "r", keep)
    per = []
    for f in (0, 1):
        us = [u for u in tg if by[u]["base"]["set_fold"] == f]
        x, nx = rate(us, "d", rem); y, ny = rate(us, "r", rem)
        per.append(f"{x}/{nx} - {y}/{ny}")
    pc = lambda x, y: f"{x}/{y} ({x / y:.0%})" if y else "-"
    print(f"| {c} | {pc(a, n)} / {pc(b, m)} | {pc(bd, n)} / {pc(br, m)} | {pc(kd, nk)} / {pc(kr, mk)} | {' ; '.join(per)} |")
