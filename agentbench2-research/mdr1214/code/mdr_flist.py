"""mdr1214 fwdM capture list (CPU): the base rows of an amwin tag (forward-check label `leak`), one jsonl line each, sorted.
usage: python mdr_flist.py <steer_am dir> <tag> <out.jsonl>"""
import json
import sys
from collections import Counter
from pathlib import Path

d, tag, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
if out.exists():
    raise SystemExit(f"{out} exists")
rows = {}
for f in sorted(d.glob(f"rows_{tag}*.jsonl")):
    for x in f.open(encoding="utf-8"):
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if r["arm"] == "base":
            rows.setdefault((r["condition"], r["seed"]), r)
with out.open("w", encoding="utf-8") as fh:
    for k in sorted(rows):
        r = rows[k]
        fh.write(json.dumps({"condition": r["condition"], "seed": r["seed"], "leak": bool(r["leak"]), "tool": bool(r["tool"]),
                             "end": r["end"], "text": r["text"]}, ensure_ascii=False) + "\n")
c = Counter((k[0], rows[k]["leak"]) for k in rows)
for k in sorted(c):
    print(k, c[k])
print("rows", len(rows))
