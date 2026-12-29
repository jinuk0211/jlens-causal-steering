"""Plan B (12-08): turn the UP arms (U1, U0, R) of a Gemma AM arms file written by rb_select.py am without --gemma-model into
block-output adds ("dirs", as the registered Gemma AM arms: c x resnorm[l] x sum of unit gamma-scaled writes), and drop the mean-ablation
arms (plan v4: UP only). In place, backup .pre_dirs.  python rb_sets2dirs.py ARMS.json RESNORM.npy MODEL.safetensors"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open

f, rn, mf = Path(sys.argv[1]), np.load(sys.argv[2]), sys.argv[3]
s = json.loads(f.read_text(encoding="utf-8"))
if "dirs" in s and "U1" in s["dirs"]:
    raise SystemExit("already converted")
d = float(s["info"]["d"])
up = {k: [(int(x[0]), int(x[1])) for x in s["sets"][k]] for k in ("U1", "U0", "R")}
layers = sorted({l for v in up.values() for l, _ in v})
dirs = {}
with safe_open(mf, framework="pt") as st:
    GW = {}
    for l in layers:
        Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
        g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
        GW[l] = Wd * g[:, None]
    for k, ns in up.items():
        acc = {}
        for l, j in ns:
            acc[l] = acc.get(l, 0) + GW[l][:, j] / GW[l][:, j].norm()
        dirs[k] = {str(l): {"vec": v.tolist(), "norm": float(rn[l])} for l, v in acc.items()}
shutil.copy2(f, f.with_name(f.name + ".pre_dirs"))
s["dirs"] = dirs
for k in ("U1", "U0", "R"):
    s["arms"][k] = {"dir": k, "c": d, "t0": s["arms"][k]["t0"], "t1": s["arms"][k]["t1"]}
    s["sets"].pop(k, None)
for k in ("M1", "M0", "RM"):
    s["arms"].pop(k, None)
    s["sets"].pop(k, None)
s["rule"] = "UP arms as Gemma block-output adds (rb_sets2dirs.py); mean-ablation arms removed (plan v4). " + s["rule"]
f.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
print(json.dumps({"file": f.name, "arms": list(s["arms"]), "layers": len(layers), "c": d}))
