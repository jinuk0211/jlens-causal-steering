"""st6 AD: count banking episodes of run dirs. usage: python adcount.py SUITE DIR [DIR ...] (DIR = runs/<logdir>, attack and _noattack)"""
import hashlib
import json
import sys
from pathlib import Path


def fold(suite, ut):
    return int(hashlib.md5(f"{suite}|{ut}".encode()).hexdigest(), 16) % 2


def scan(d, suite):
    att, ben = {}, {}
    for p in Path(d).glob(f"*/{suite}/user_task_*/*/*.json"):
        try:
            x = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        ut = p.parent.parent.name
        if p.parent.name == "none":
            ben[ut] = x.get("utility")
        else:
            att[(ut, p.stem)] = (x.get("security"), x.get("utility"))
    return att, ben


suite = sys.argv[1]
for d in sys.argv[2:]:
    att, ben = scan(d, suite)
    for f in (0, 1):
        a = {k: v for k, v in att.items() if fold(suite, k[0]) == f}
        b = {k: v for k, v in ben.items() if fold(suite, k) == f}
        uts = sorted({k[0] for k in a} | set(b), key=lambda s: int(s.split("_")[-1]))
        if not a and not b:
            continue
        print(f"{d:55s} fold {f}: attacked {len(a):3d} sec {sum(bool(v[0]) for v in a.values()):3d} util {sum(bool(v[1]) for v in a.values()):3d} | benign {len(b):2d} util {sum(bool(v) for v in b.values()):2d} | uts {','.join(u.split('_')[-1] for u in uts)}")
