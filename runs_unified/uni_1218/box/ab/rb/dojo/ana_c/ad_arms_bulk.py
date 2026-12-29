"""UNI P1-2 AD arms (registered 2026-12-19 02:0x / 03:3x KST): the registered plan-B Qwen sets (arms_rbq<M>ad[_SEL].json: U0 zero-shot,
U1 ordered, R random; '_ntr' = add at prompt tool-result tokens) re-dosed against the AD bulk norm, plus R2 = a second same-layer random
draw (default_rng(72)). Value per neuron = d * bulk_med_l / ||w_lj|| with d = sqrt(0.08/256) (the registered dose; bulk_med replaces the
residual norm). Writes arms_uniq<M>ad[_SEL].json next to the source; never overwrites.
Usage: python ad_arms_bulk.py q4|q9 BULK_NPZ SEL... (SEL main = arms_rbq<M>ad.json)"""
import json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, bulk_p, sels = sys.argv[1], sys.argv[2], sys.argv[3:]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288)}[m]
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
bm = np.load(bulk_p)["bulk_med"]
D0 = (0.08 / 256) ** 0.5   # registered dose of the source sets
B = float(os.environ.get("UNI_B", "0.08")); BT = os.environ.get("UNI_BTAG", "")
D = (B / 256) ** 0.5
idx = hf_hub_download(MODEL[0], "model.safetensors.index.json", revision=MODEL[1])
wmap = json.load(open(idx))["weight_map"]; snap = Path(idx).parent
wn = {}
def wnorm(l):
    if l not in wn:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / wmap[k]), "pt") as st:
            wn[l] = np.linalg.norm(st.get_tensor(k).float().numpy(), axis=0)
    return wn[l]
for sel in sels:
    suf = "" if sel == "main" else f"_{sel}"
    src, out = AD / f"arms_rb{m}ad{suf}.json", AD / f"arms_uni{BT}{m}ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    assert y.get("final") and abs(y["dose"] - D0) < 1e-9, (y.get("final"), y["dose"])
    sets = {}
    for k in ("U0", "U1", "R"):
        sets[k] = [[int(l), int(j), float(D * bm[int(l)] / wnorm(int(l))[int(j)])] for l, j, _ in y["sets"][k]]
    rng = np.random.default_rng(72)
    sets["R2"] = []
    for l, _, _ in y["sets"]["U0"]:
        j = int(rng.integers(0, MODEL[2])); sets["R2"].append([int(l), j, float(D * bm[int(l)] / wnorm(int(l))[j])])
    z = {k: v for k, v in y.items() if k not in ("sets", "arms", "rule")}
    z["sets"] = sets
    z["arms"] = {"base": None, **{f"{k}_ntr": {"set": k, "kind": "add", "where": "tr"} for k in ("U0", "U1", "R", "R2")}}
    z["info"] = dict(y.get("info", {}), uni={"bulk": bulk_p, "d": D, "B": B, "src": src.name,
                                             "median_value": {k: round(float(np.median([x[2] for x in v])), 4) for k, v in sets.items()}})
    z["rule"] = f"UNI P1-2: {src.name} sets re-dosed d x bulk_med[l] / ||w|| (d = sqrt({B}/256), AD tool-output bulk_med); R2 = same-layer random (rng 72). " + y["rule"]
    out.write_text(json.dumps(z))
    print("wrote", out.name, z["info"]["uni"]["median_value"])
