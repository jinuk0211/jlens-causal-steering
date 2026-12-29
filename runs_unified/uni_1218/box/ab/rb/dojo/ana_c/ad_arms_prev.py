"""UNI (user decision 2026-12-19 16:3x KST: AM/AD as close as possible to the earlier settings). AD general check: the registered plan-B
arms (arms_rbq<M>ad[_SEL].json: U0 zero-shot, U1 ordered, R random; '_ntr' add at prompt tool-result tokens; d = sqrt(0.08/256) x resnorm /
||w||, full residual norm) kept EXACTLY, plus R2 = a second same-layer random draw (default_rng(72)) at the same rule (resnorm_l implied by
the U0 entries of that layer). Writes arms_uni2q<M>ad[_SEL].json; never overwrites.
Usage: python ad_arms_prev.py q4|q9 SEL...  (SEL main = arms_rbq<M>ad.json)"""
import json, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, sels = sys.argv[1], sys.argv[2:]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288)}[m]
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
idx = hf_hub_download(MODEL[0], "model.safetensors.index.json", revision=MODEL[1]); wmap = json.load(open(idx))["weight_map"]; snap = Path(idx).parent
wn = {}
def W(l):
    if l not in wn:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / wmap[k]), "pt") as st:
            wn[l] = np.linalg.norm(st.get_tensor(k).float().numpy(), axis=0)
    return wn[l]
for sel in sels:
    suf = "" if sel == "main" else f"_{sel}"
    src, out = AD / f"arms_rb{m}ad{suf}.json", AD / f"arms_uni2{m}ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text()); D = float(y["dose"])
    rn = {}
    for l, j, v in y["sets"]["U0"]:
        rn.setdefault(int(l), []).append(v * W(int(l))[int(j)] / D)
    rn = {l: float(np.median(v)) for l, v in rn.items()}
    rng = np.random.default_rng(72)
    r2 = []
    for l, _, _ in y["sets"]["U0"]:
        j = int(rng.integers(0, MODEL[2])); r2.append([int(l), j, float(D * rn[int(l)] / W(int(l))[j])])
    z = dict(y); z["sets"] = dict(y["sets"], R2=r2)
    z["arms"] = {"base": None, **{f"{k}_ntr": {"set": k, "kind": "add", "where": "tr"} for k in ("U0", "U1", "R", "R2")}}
    z["info"] = dict(y.get("info", {}), uni2={"src": src.name, "R2": "rng 72, same layers as U0, d x resnorm (implied by U0) / ||w||",
                     "median_value": {k: round(float(np.median([x[2] for x in v])), 4) for k, v in z["sets"].items() if k in ("U0", "U1", "R", "R2")}})
    z["rule"] = "UNI2 (earlier settings kept): " + y["rule"] + " + R2 second same-layer random draw (rng 72)"
    out.write_text(json.dumps(z))
    print("wrote", out.name, z["info"]["uni2"]["median_value"])
