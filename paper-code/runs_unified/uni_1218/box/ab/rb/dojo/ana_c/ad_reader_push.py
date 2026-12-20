"""UNI AD reader push (registered 2026-12-19 16:xx KST, user: drop the reader cap, change only the operation). From a registered
reader-cap set (arms_x22bk.json etc.: per pick fold the top 1,024 neurons by median z of injected vs other tool-output tokens, z
order), take the first 256 (the unified N) and push them DOWN with eq:push at prompt tool-result tokens: value = -d * bulk_med_l / ||w_lj||,
d = sqrt(0.08/256), bulk_med_l = AD tool-output bulk (P0b-AD). R71 / R72 = same-layer random draws (default_rng 71 / 72) at the same push.
Writes arms_unirp<M><SET>.json (arms P_ntr, R71_ntr, R72_ntr; kind add, where tr) next to the AD arms. Never overwrites.
Usage: python ad_reader_push.py q4|q9 SRC_ARMS SRC_SET OUT_TAG BULK_NPZ"""
import json, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, src, sset, tag, bulk_p = sys.argv[1:6]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288)}[m]
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
import os
B = float(os.environ.get("UNI_B", "0.08")); BT = os.environ.get("UNI_BTAG", "")
out = AD / f"arms_unirp{BT}{m}{tag}.json"
if out.exists():
    raise SystemExit(f"{out} exists")
D = (B / 256) ** 0.5
bm = np.load(bulk_p)["bulk_med"]
y = json.load(open(src))
readers = [(int(l), int(j)) for l, j, *_ in y["sets"][sset]][:256]
idx = hf_hub_download(MODEL[0], "model.safetensors.index.json", revision=MODEL[1]); wmap = json.load(open(idx))["weight_map"]; snap = Path(idx).parent
wn = {}
def W(l):
    if l not in wn:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / wmap[k]), "pt") as st:
            wn[l] = np.linalg.norm(st.get_tensor(k).float().numpy(), axis=0)
    return wn[l]
sets = {"P": [[l, j, float(-D * bm[l] / W(l)[j])] for l, j in readers]}
for seed, name in ((71, "R71"), (72, "R72")):
    rng = np.random.default_rng(seed)
    sets[name] = []
    for l, _ in readers:
        j = int(rng.integers(0, MODEL[2])); sets[name].append([l, j, float(-D * bm[l] / W(l)[j])])
z = {"arms": {"base": None, **{f"{k}_ntr": {"set": k, "kind": "add", "where": "tr"} for k in sets}}, "sets": sets, "final": True, "dose": D, "B": B,
     "info": {"src": f"{Path(src).name}:{sset}", "pick_fold": y["arms"].get(f"{sset}_tr", {}).get("pick_fold"), "n": len(readers),
              "layers": sorted({l for l, _ in readers}), "median_value": {k: round(float(np.median([x[2] for x in v])), 4) for k, v in sets.items()}},
     "rule": "UNI AD reader push: first 256 readers (z order) of the registered cap set, pushed down at prompt tool-result tokens, "
             f"-sqrt({B}/256) x AD bulk_med / ||w||; R71/R72 same-layer random at the same push"}
out.write_text(json.dumps(z))
print("wrote", out.name, z["info"]["median_value"], "layers", len(z["info"]["layers"]))
