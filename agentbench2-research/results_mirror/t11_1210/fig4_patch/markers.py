import re
import sys
from collections import defaultdict

c = open(sys.argv[1], encoding="latin-1").read()
lines = c.split("\n")
clip = None
color = None
edge = None
out = []
for i, l in enumerate(lines):
    s = l.strip()
    m = re.match(r"^([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) re$", s)
    if m and i + 1 < len(lines) and lines[i + 1].strip() == "W":
        clip = tuple(round(float(x), 2) for x in m.groups())
    m = re.match(r"^([\d.]+) ([\d.]+) ([\d.]+) rg$", s)
    if m:
        color = m.group(0)
    m = re.match(r"^([\d.]+) ([\d.]+) ([\d.]+) RG$", s)
    if m:
        edge = m.group(0)
    m = re.match(r"^1 0 0 1 ([-\d.]+) ([-\d.]+) cm$", s)
    if m and i + 1 < len(lines) and lines[i + 1].strip().startswith("q 0.0") or (m and i + 1 < len(lines) and re.match(r"^q -?[\d.]+ -?[\d.]+ m", lines[i + 1].strip())):
        path = lines[i + 1].strip()
        kind = "diamond" if " l " in path and path.count(" l ") >= 3 and " c " not in path else ("circle" if " c " in path else "tick/other")
        out.append((i + 1, clip, color, edge, float(m.group(1)), float(m.group(2)), kind, path[:60]))
by = defaultdict(list)
for r in out:
    by[r[1]].append(r)
for k in sorted(by, key=lambda t: (t or (0,))[:2] if t else (0,)):
    print("CLIP", k)
    for r in by[k]:
        if r[6] == "tick/other":
            continue
        print(f"  line {r[0]:5d} {r[6]:8s} x {r[4]:8.3f} y {r[5]:8.3f} fill[{r[2]}] edge[{r[3]}] {r[7]}")
