"""UNI AD random draw 1 = same-layer uniform draw with numpy default_rng(71) (12-19 23:2x KST, user: consistent setting first).
Same rule as PB R71 and AM r1_cn256: for each entry of U0 (same per-layer counts as U1), j = rng.integers(0, NN); value = d * bulk_med[l] / ||w_lj||.
U0, U1, R2 (rng 72) are copied unchanged from the source file. Writes arms_unib016r71q<M>ad[_SEL].json; never overwrites.
Usage: python ad_r71.py q4|q9 SEL...  (SEL main = arms_unib016q<M>ad.json)"""
import json, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, sels = sys.argv[1], sys.argv[2:]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288)}[m]
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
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
    src, out = AD / f"arms_unib016{m}ad{suf}.json", AD / f"arms_unib016r71{m}ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    u = y["info"]["uni"]; D = float(u["d"]); bm = np.load(u["bulk"])["bulk_med"]
    assert abs(D - (0.16 / 256) ** 0.5) < 1e-12, D
    for k in ("U0", "U1", "R2"):
        for l, j, v in y["sets"][k]:
            assert abs(v - D * bm[int(l)] / wnorm(int(l))[int(j)]) < 1e-6 * max(1.0, abs(v)), (k, l, j, v)
    rng = np.random.default_rng(71)
    r71 = []
    for l, _, _ in y["sets"]["U0"]:
        l = int(l); j = int(rng.integers(0, MODEL[2])); r71.append([l, j, float(D * bm[l] / wnorm(l)[j])])
    old_r = y["sets"]["R"]
    y["sets"]["R"] = r71
    u["R_rule"] = "R = same-layer uniform draw, default_rng(71) over U0 entries (12-19 23:2x KST redraw; replaces the plan-B registered random set)"
    u["median_value"] = {k: round(float(np.median([x[2] for x in v])), 4) for k, v in y["sets"].items()}
    u["src_r71"] = src.name
    y["rule"] = "UNI AD (R = rng 71 same-layer draw, R2 = rng 72): " + y["rule"]
    out.write_text(json.dumps(y))
    same = sorted((int(l), int(j)) for l, j, _ in r71) == sorted((int(l), int(j)) for l, j, _ in old_r)
    print("wrote", out.name, u["median_value"], "layer counts equal", sorted(set((int(l)) for l, _, _ in r71)) == sorted(set(int(l) for l, _, _ in old_r)), "identical to old R", same)
