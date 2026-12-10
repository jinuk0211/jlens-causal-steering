#!/bin/bash
# Window ablation setup (CPU only): patch pb_serve_v4.py (pbw_patch.py), four arms files copied from the registered E4B sets (x1 = s0nm64g,
# x0.5 = s0nm64gd50, both with radd), base_r rows linked from s0nm64g.
set -e
W=/home/project-b/LJW/agentbench2/pbg/ana
cd $W
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
grep -q PB_PRENAME_MODE pb_serve_v4.py || $HPY pbw_patch.py pb_serve_v4.py
$HPY -m py_compile pb_serve_v4.py pbw_norm.py pbw_summary.py && echo compiled
diff pb_serve_v4.py.pre_window pb_serve_v4.py | head -60
$HPY - <<'P'
import json
from pathlib import Path
PB = Path("pb")
V = {"s0nm64gd50w64": ("s0nm64gd50", "W64 at x0.5 (sum d^2 0.08, the AM energy): prename capped at 64 decode rows (PB_PRENAME_MAX=64)"),
     "s0nm64gd50wn": ("s0nm64gd50", "W-name at x0.5: edit only from the generated <|tool_call> token to the end of the tool name (PB_PRENAME_MODE=callname)"),
     "s0nm64gw64": ("s0nm64g", "W64 at x1: prename capped at 64 decode rows (PB_PRENAME_MAX=64)"),
     "s0nm64gwn": ("s0nm64g", "W-name at x1: edit only from the generated <|tool_call> token to the end of the tool name (PB_PRENAME_MODE=callname)")}
for dst, (src, note) in V.items():
    out = PB / f"arms_{dst}.json"
    if not out.exists():
        s = json.loads((PB / f"arms_{src}.json").read_text(encoding="utf-8"))
        assert "radd" in s, src
        s["rule"] = f"window ablation (user 12-04 18:5x), {note}; sets and radd of arms_{src}.json unchanged. " + s["rule"]
        s.setdefault("info", {})["window"] = note
        out.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    for f in (0, 1):
        for ext in ("jsonl", "DONE"):
            l = PB / "replay" / f"{dst}_base_r_s{f}_a6000.{ext}"
            if not l.exists() and not l.is_symlink():
                l.symlink_to(f"s0nm64g_base_r_s{f}_a6000.{ext}")
    s = json.loads(out.read_text(encoding="utf-8"))
    print(dst, "dose", s["info"]["dose"], "radd sets", sorted(s["radd"]), "units", s.get("units"))
P
ls -la pb/replay | grep -E "w64|wn" | head
