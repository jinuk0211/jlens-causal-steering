#!/bin/bash
# Pre-call window setup (CPU only): patch pb_serve_v4.py (pbwp_patch.py), two arms files from the registered E4B set s0nm64g,
# base_r rows linked from s0nm64g.
#   s0nm64gwp   radd unchanged (registered dose, -0.0707 x resnorm[l] per neuron)
#   s0nm64gbwp  radd x bulk_med[l] / resnorm[l] (pb/logs/norm_E4B.json): -0.0707 x the bulk norm per neuron
set -e
W=/home/project-b/LJW/agentbench2/pbg/ana
cd $W
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
grep -q '"precall"' pb_serve_v4.py || $HPY pbwp_patch.py pb_serve_v4.py
$HPY -m py_compile pb_serve_v4.py pbw_summary.py && echo compiled
diff pb_serve_v4.py.pre_precall pb_serve_v4.py || true
$HPY - <<'P'
import json
from pathlib import Path
import numpy as np
PB = Path("pb")
src = json.loads((PB / "arms_s0nm64g.json").read_text(encoding="utf-8"))
nrm = json.loads((PB / "logs" / "norm_E4B.json").read_text(encoding="utf-8"))["layers"]
rn = np.load("search/am/refstats.npz")["resnorm"]
win = ("W-precall: the last prompt row and decode rows until the model generates <|tool_call> (PB_PRENAME_MODE=precall); "
       "the call header and the tool name are not edited")
out = {}
s = json.loads(json.dumps(src))
s["rule"] = f"pre-call window (user 12-07), {win}; sets and radd of arms_s0nm64g.json unchanged. " + s["rule"]
s["info"]["window"] = win
out["s0nm64gwp"] = s
s = json.loads(json.dumps(src))
f = {l: nrm[l]["bulk_med"] / nrm[l]["resnorm"] for l in nrm}
for k in s["radd"]:
    for l in list(s["radd"][k]):
        s["radd"][k][l] = (np.asarray(s["radd"][k][l], dtype=np.float64) * f[l]).tolist()
s["rule"] = (f"pre-call window + dose on the bulk norm (user 12-07), {win}; radd of arms_s0nm64g.json x bulk_med[l] / resnorm[l] "
             "(pb/logs/norm_E4B.json: median token norm of the layer's block output without its 8 largest mean-square dims, "
             "32 AM chunks, CPU fp32), i.e. -0.0707 x the bulk norm per neuron; rH sets scaled the same way. " + s["rule"])
s["info"]["window"] = win
s["info"]["dose_ref"] = "bulk"
s["info"]["bulk_scale"] = {l: round(f[l], 4) for l in sorted(src["radd"]["H1024@0"], key=int)}
out["s0nm64gbwp"] = s
for name, s in out.items():
    p = PB / f"arms_{name}.json"
    if not p.exists():
        p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    s = json.loads(p.read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0"):
        r = {l: float(np.linalg.norm(np.asarray(v))) for l, v in s["radd"][k].items()}
        print(name, k, "sum ||radd||/resnorm", round(sum(r[l] / rn[int(l)] for l in r), 2),
              "sum ||radd||/bulk", round(sum(r[l] / nrm[l]["bulk_med"] for l in r), 2), "layers", len(r))
    for fo in (0, 1):
        for ext in ("jsonl", "DONE"):
            l = PB / "replay" / f"{name}_base_r_s{fo}_a6000.{ext}"
            if not l.exists() and not l.is_symlink():
                l.symlink_to(f"s0nm64g_base_r_s{fo}_a6000.{ext}")
print("bulk scale", out["s0nm64gbwp"]["info"]["bulk_scale"])
P
ls -la pb/replay | grep -E "gwp|gbwp"
grep -n -E "^replay_run|PB_MEM|retry|free" pb_lib.sh | head
