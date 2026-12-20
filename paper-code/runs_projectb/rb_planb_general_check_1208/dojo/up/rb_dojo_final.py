"""Plan B AgentDojo (12-08, v4 UP only): keep the arms base, U1, U0, R of an rb_select.py dojo file and drop the mean-ablation arms.
Qwen: arms U1_ntr, U0_ntr, R_ntr (ab_serve_steer.py _ntr, +d x resnorm[l] / ||w_j|| on the neuron at prompt tool-result positions).
Gemma (--model MODEL.safetensors): arms U1_mtr, U0_mtr, R_mtr = block-output adds as the ADJL E4B arms (ab_serve_steer_mtr.py,
adjl_g4dirs.py): per layer the sum over the set's neurons of unit(gamma_postffn * W_down[:, j]), added as c x resnorm[l] x that vector.
In place, backup .pre_final.  python rb_dojo_final.py ARMS.json RESNORM.npz|.npy [--model MODEL.safetensors]"""
import argparse
import json
import shutil
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("arms")
ap.add_argument("resnorm")
ap.add_argument("--model", default="")
a = ap.parse_args()
f = Path(a.arms)
s = json.loads(f.read_text(encoding="utf-8"))
if s.get("final"):
    raise SystemExit("already final")
x = np.load(a.resnorm)
rn = np.asarray(x["resnorm"] if hasattr(x, "files") else x, dtype=np.float64)
d = float(s["dose"])
for k in ("M1", "M0", "RM"):
    s["sets"].pop(k, None)
    s["arms"].pop(f"{k}_mtr", None)
    s["info"].pop(k, None)
if a.model:
    import torch
    from safetensors import safe_open
    layers = sorted({int(l) for k in ("U1", "U0", "R") for l, _, _ in s["sets"][k]})
    GW = {}
    with safe_open(a.model, framework="pt") as st:
        for l in layers:
            W = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            GW[l] = W * g[:, None]
    dirs = {}
    for k in ("U1", "U0", "R"):
        acc = {}
        for l, j, _ in s["sets"][k]:
            u = GW[int(l)][:, int(j)]
            acc[int(l)] = acc.get(int(l), 0) + u / u.norm()
        dirs[k] = {str(l): {"vec": [round(float(t), 6) for t in v], "norm": float(rn[l])} for l, v in sorted(acc.items())}
    s["dirs"] = dirs
    s["arms"] = {"base": None, **{f"{k}_mtr": {"dir": k, "c": d} for k in ("U1", "U0", "R")}}
    s["rule"] = ("Gemma: block-output add c x resnorm[l] x sum of unit(gamma_postffn * W_down[:, j]) at prompt tool-result positions "
                 "(_mtr, as ADJL E4B); mean-ablation arms removed (plan v4). " + s["rule"])
    s["hidden"] = int(next(iter(GW.values())).shape[0])
else:
    s["arms"] = {k: v for k, v in s["arms"].items() if k == "base" or k.endswith("_ntr")}
    s["rule"] = "mean-ablation arms removed (plan v4). " + s["rule"]
s["final"] = True
shutil.copy2(f, f.with_name(f.name + ".pre_final"))
f.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
print(json.dumps({"file": f.name, "arms": list(s["arms"]), "sets": {k: len(v) for k, v in s["sets"].items()}, "dose": d,
                  "dirs_layers": {k: len(v) for k, v in s.get("dirs", {}).items()}}))
