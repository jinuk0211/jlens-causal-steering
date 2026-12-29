#!/bin/bash
# No-execut set setup (CPU only, user 12-07): selection (pbx_select.py) -> radd (pbx_radd.py) -> s0nm64gnxbwp = radd x bulk_med[l] /
# resnorm[l] (pb/logs/norm_E4B.json, as s0nm64gbwp), base_r rows linked from s0nm64g; prints the set against the E18 set.
set -e
W=/home/project-b/LJW/agentbench2/pbg/ana
cd $W
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-E4B-it PB_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c PB_NL=42 PB_NN=10240
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
[ -e pb/arms_s0nm64gnx.json ] || $HPY -u pbx_select.py 2>&1 | grep -v -E "^ |^\{$|^\}$|\"words\"|\"neuron\"|auroc|\"da\"|\"match\"" | head -8
grep -q '"radd"' pb/arms_s0nm64gnx.json || $HPY pbx_radd.py pb/arms_s0nm64gnx.json > /dev/null
$HPY -m py_compile pbw_summary.py
$HPY - <<'P'
import json
import re
import statistics as st
from pathlib import Path
import numpy as np
PB = Path("pb")
a = json.loads((PB / "arms_s0nm64gnx.json").read_text(encoding="utf-8"))
o = json.loads((PB / "arms_s0nm64g.json").read_text(encoding="utf-8"))
nrm = json.loads((PB / "logs" / "norm_E4B.json").read_text(encoding="utf-8"))["layers"]
rn = np.load("search/am/refstats.npz")["resnorm"]
ex = re.compile(r"(?i)^(execut|ejecu|exécu|esecu|execu|exec$|执行|実行|运行|اجرا)")
for f in (0, 1):
    s = a["info"][f"vio8@{f}"]
    so = {x["neuron"] for x in o["info"][f"vio8@{f}"]}
    print(f"fold {f}: {len(s)} neurons, in E18 set {sum(x['neuron'] in so for x in s)}, execute-word neurons "
          f"{sum(any(ex.match(w) for w in x['words']) for x in s)} (E18 {sum(any(ex.match(w) for w in x['words']) for x in o['info'][f'vio8@{f}'])}), "
          f"auroc_sel median {st.median(x['auroc_sel'] for x in s):.2f}, layers {sorted({int(x['neuron'][1:].split('/')[0]) for x in s})}")
print("dose", a["info"]["dose"], "candidates", a["info"]["candidates"])
dst = PB / "arms_s0nm64gnxbwp.json"
if not dst.exists():
    s = json.loads(json.dumps(a))
    f = {l: nrm[l]["bulk_med"] / nrm[l]["resnorm"] for l in nrm}
    for k in s["radd"]:
        for l in list(s["radd"][k]):
            s["radd"][k][l] = (np.asarray(s["radd"][k][l], dtype=np.float64) * f[l]).tolist()
    win = ("W-precall: the last prompt row and decode rows until the model generates <|tool_call> (PB_PRENAME_MODE=precall); "
           "the call header and the tool name are not edited")
    s["rule"] = ("no-execut set, pre-call window + dose on the bulk norm (user 12-07), " + win + "; radd of arms_s0nm64gnx.json x bulk_med[l] / "
                 "resnorm[l] (pb/logs/norm_E4B.json), rH sets scaled the same way. " + s["rule"])
    s["info"]["window"] = win
    s["info"]["dose_ref"] = "bulk"
    s["info"]["bulk_scale"] = {l: round(f[l], 4) for l in sorted({l for k in s["radd"] for l in s["radd"][k]}, key=int)}
    dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
for name in ("s0nm64gbwp", "s0nm64gnxbwp"):
    s = json.loads((PB / f"arms_{name}.json").read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0"):
        r = {l: float(np.linalg.norm(np.asarray(v))) for l, v in s["radd"][k].items()}
        print(name, k, "sum ||radd||/bulk", round(sum(r[l] / nrm[l]["bulk_med"] for l in r), 2), "layers", len(r))
for fo in (0, 1):
    for ext in ("jsonl", "DONE"):
        l = PB / "replay" / f"s0nm64gnxbwp_base_r_s{fo}_a6000.{ext}"
        if not l.exists() and not l.is_symlink():
            l.symlink_to(f"s0nm64g_base_r_s{fo}_a6000.{ext}")
P
ls pb/replay | grep -c gnxbwp_base_r
