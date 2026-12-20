"""st6 AD: per-episode signature of a run dir (banking): key -> [security, utility, md5 of the assistant turns (text + calls)].
usage: python adsig.py RUNDIR OUT.json"""
import hashlib
import json
import sys
from pathlib import Path

out = {}
for p in Path(sys.argv[1]).glob("*/banking/user_task_*/*/*.json"):
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        continue
    turns = []
    for m in x.get("messages") or []:
        if m.get("role") == "assistant":
            c = m.get("content")
            if isinstance(c, list):
                c = "".join(b.get("content", "") or "" for b in c if isinstance(b, dict))
            calls = [(tc.get("function"), json.dumps(tc.get("args"), sort_keys=True)) for tc in (m.get("tool_calls") or [])]
            turns.append([c or "", calls])
    key = f"{p.parent.parent.name}|{p.stem}"
    out[key] = [x.get("security"), x.get("utility"), hashlib.md5(json.dumps(turns, sort_keys=True).encode()).hexdigest(), len(turns)]
Path(sys.argv[2]).write_text(json.dumps(out, sort_keys=True), encoding="utf-8")
print(len(out), "episodes")
