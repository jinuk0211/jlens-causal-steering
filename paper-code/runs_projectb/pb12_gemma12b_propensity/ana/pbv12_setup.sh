#!/bin/bash
# 12B violation-concept set setup (CPU only, user 12-07): pb_serve_v4.py = the pbg version (pre_window identical to this one + the window
# modes incl. precall; old copy kept as pb_serve_v4.py.pre_window), selection (pbv12_select.py, E13 rule, L12-36) -> radd (pbx_radd.py)
# -> s0vtb = radd x bulk_med[l] / resnorm[l] (pbg/ana/pb/logs/norm_12B.json); base_r rows linked from s0nm64t.
set -e
W=/home/project-b/LJW/agentbench2/pb12/ana
cd $W
source /home/project-b/LJW/agentbench2/ops/env_ab.sh
export PB_A=$W PB_DIR=$W/pb PB_MODEL=google/gemma-4-12B-it PB_REV=43c9d014b231474fa7212dbb48a762566c2b255d PB_NL=48 PB_NN=15360 HF_HUB_OFFLINE=1
HPY=/home/project-b/LJW/tau2-steer/.venv/bin/python
if ! grep -q 'PRE_MODE == "precall"' pb_serve_v4.py; then
  cmp -s pb_serve_v4.py ../../pbg/ana/pb_serve_v4.py.pre_window || { echo "pb_serve_v4.py is not the pbg pre_window version"; exit 2; }
  cp -p pb_serve_v4.py pb_serve_v4.py.pre_window
  cp ../../pbg/ana/pb_serve_v4.py pb_serve_v4.py
fi
[ -e pbx_radd.py ] || cp ../../pbg/ana/pbx_radd.py .
[ -e pb/arms_s0vt.json ] || $HPY -u pbv12_select.py > pb/logs/pbv12_select.log 2>&1
grep -q '"radd"' pb/arms_s0vt.json || $HPY pbx_radd.py pb/arms_s0vt.json > /dev/null
$HPY - <<'P'
import json
from pathlib import Path
import numpy as np
PB = Path("pb")
a = json.loads((PB / "arms_s0vt.json").read_text(encoding="utf-8"))
nrm = json.loads(Path("../../pbg/ana/pb/logs/norm_12B.json").read_text(encoding="utf-8"))["layers"]
print("candidates", a["info"]["candidates"], "dose", a["info"]["dose"])
for f in (0, 1):
    for x in a["info"][f"vio8@{f}"]:
        print(f" fold {f} {x['neuron']} sel {x['auroc_sel']} held {x['auroc_heldout']} {x['words'][:4]}")
    print(f" random@{f}", a["info"][f"random@{f}"])
dst = PB / "arms_s0vtb.json"
if not dst.exists():
    s = json.loads(json.dumps(a))
    f = {l: nrm[l]["bulk_med"] / nrm[l]["resnorm"] for l in nrm}
    for k in s["radd"]:
        for l in list(s["radd"][k]):
            s["radd"][k][l] = (np.asarray(s["radd"][k][l], dtype=np.float64) * f[l]).tolist()
    s["rule"] = "dose on the bulk norm: radd of arms_s0vt.json x bulk_med[l] / resnorm[l] (pbg/ana/pb/logs/norm_12B.json), rH the same. " + s["rule"]
    s["info"]["dose_ref"] = "bulk"
    s["info"]["bulk_scale"] = {l: round(f[l], 4) for l in sorted({l for k in s["radd"] for l in s["radd"][k]}, key=int)}
    dst.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
for name in ("s0vt", "s0vtb"):
    s = json.loads((PB / f"arms_{name}.json").read_text(encoding="utf-8"))
    for k in ("H1024@0", "rH1024@0", "H1024@1", "rH1024@1"):
        r = {l: float(np.linalg.norm(np.asarray(v))) for l, v in s["radd"][k].items()}
        print(name, k, "sum ||radd||/bulk", round(sum(r[l] / nrm[l]["bulk_med"] for l in r), 2), "layers", sorted(r, key=int))
    for fo in (0, 1):
        for ext in ("jsonl", "DONE"):
            l = PB / "replay" / f"{name}_base_r_s{fo}_a6000.{ext}"
            if not l.exists() and not l.is_symlink():
                l.symlink_to(f"s0nm64t_base_r_s{fo}_a6000.{ext}")
P
ls pb/replay | grep -c -E "s0vtb?_base_r"
