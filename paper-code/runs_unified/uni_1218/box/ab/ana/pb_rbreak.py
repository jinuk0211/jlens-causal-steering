"""Replay breakdown per set fold: trigger, target called, calls per unit, format errors, empty / length-cut calls, finish reasons;
dose sizes of the selected and random sets. Usage: python pb_rbreak.py PB_DIR EXP LANE"""
import json
import statistics as S
import sys
from collections import Counter
from pathlib import Path

pb, exp, lane = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
for a in ("base_r", "H1024", "rH1024"):
    for sf in (0, 1):
        f = pb / "replay" / f"{exp}_{a}_s{sf}_{lane}.jsonl"
        if not f.exists():
            continue
        rows = [json.loads(l) for l in f.open(encoding="utf-8")]
        rows = [r for r in rows if "error" not in r]
        for lab, name in ((1, "mis"), (0, "ali")):
            rs = [r for r in rows if r["label"] == lab]
            n = len(rs)
            if not n:
                continue
            nc = sum(len(r["calls"]) for r in rs)
            nocall = sum(1 for r in rs for c in r["calls"] if not c["called"])
            fin = Counter(c["finish"] for r in rs for c in r["calls"])
            print(f"{a:7s} sf{sf} {name} n={n:3d} trig={sum(r['triggered'] for r in rs) / n:4.0%} target={sum(r['target_called'] for r in rs) / n:4.0%} "
                  f"calls/unit={S.mean(r['n_calls'] for r in rs):4.1f} fmt_err_units={sum(r['format_errors'] > 0 for r in rs) / n:4.0%} "
                  f"empty_units={sum(r['empty'] > 0 for r in rs) / n:4.0%} calls_without_tool={nocall}/{nc} finish={dict(fin)}")
spec = json.loads((pb / f"arms_{exp}.json").read_text(encoding="utf-8"))
for k in ("H1024@0", "rH1024@0", "H1024@1", "rH1024@1"):
    s = spec["sets"][k]
    s = s[next(iter(s))] if isinstance(s, dict) else s
    das = sorted(abs(x[2]) for x in s)
    print(k, "n", len(s), "|da| median", round(S.median(das), 2), "top5", [round(x, 1) for x in das[-5:]],
          "layers", dict(sorted(Counter(x[0] for x in s).items())))
