"""UNI P1-4 arms (registered 2026-12-18 23:58 KST): the registered pbfail_1215 failure sets, rescaled to B = 0.08 against the bulk
norm, plus two same-layer random draws (seeds 71, 72) at the same dose. Never overwrites.
Qwen (op shift, value = activation shift): v' = v * (d'/d_old) * ratio_l ; random v = -d' * ratio_l * rn_l / ||w_rj||, with
  rn_l = |v| * ||w_lj|| / d_old taken from the registered entries of that layer (median).
Gemma (op radd, value = signed dose): k' = sign(k) * d' ; radd_l = sum_j k' * ratio_l * rn_l * u_j, u_j = unit(gamma_postffn * W_down[:, j]),
  rn_l = g4_resnorm.npy (the resnorm of the registered radd arms); random k = -d'.
Usage: python p14_arms.py TAG ARMS_IN D_OLD BULK_NPZ OUT [RESNORM_NPY]"""
import json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download, HfApi
from safetensors import safe_open

tag, fin, d_old, bulk_p, out = sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), sys.argv[4], Path(sys.argv[5])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
gem = tag.startswith("g")
spec = json.loads(fin.read_text(encoding="utf-8"))
ratio = np.load(bulk_p)["ratio"]
D = (float(os.environ.get("UNI_B", "0.08")) / 256) ** 0.5
model, rev = os.environ["PB_MODEL"], os.environ["PB_REV"]
NN = int(os.environ["PB_NN"])
try:
    idx_f = hf_hub_download(model, "model.safetensors.index.json", revision=rev)
    wmap = json.load(open(idx_f))["weight_map"]
except Exception:
    idx_f = hf_hub_download(model, "model.safetensors", revision=rev)   # single-file checkpoint (Gemma-4-E4B-it)
    wmap = None
snap = Path(idx_f).parent
cache = {}


def wcols(l):
    if l not in cache:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        fn = snap / (wmap[k] if wmap else "model.safetensors")
        with safe_open(str(fn), "pt") as st:
            W = st.get_tensor(k).float().numpy()
            if gem:
                g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()
                W = W * g[:, None]
        cache[l] = (W, np.linalg.norm(W, axis=0))
    return cache[l]


cats = spec["cats"]
new = {k: v for k, v in spec.items() if k not in ("sets", "radd", "info", "rule")}
new["sets"], info = {}, {}
rn_g = np.load(sys.argv[6]) if gem else None
radd = {}
for f in (0, 1):
    ent = spec["sets"][f"H1024@{f}"][cats[0]]
    assert all(spec["sets"][f"H1024@{f}"][c] == ent for c in cats)
    layers = sorted({int(l) for l, _, _ in ent})
    if gem:
        rn = {l: float(rn_g[l]) for l in layers}
    else:
        rn = {l: float(np.median([abs(v) * wcols(l)[1][j] / d_old for ll, j, v in ent if int(ll) == l])) for l in layers}
    arms = {"H1024": [], "R71": [], "R72": []}
    for l, j, v in ent:
        l, j = int(l), int(j)
        arms["H1024"].append([l, j, float(np.sign(v) * D) if gem else float(v * (D / d_old) * ratio[l])])
    for seed, name in ((71, "R71"), (72, "R72")):
        rng = np.random.default_rng(seed)
        for l, _, _ in ent:
            l = int(l); j = int(rng.integers(0, NN))
            arms[name].append([l, j, float(-D) if gem else float(-D * ratio[l] * rn[l] / wcols(l)[1][j])])
    for name, e in arms.items():
        key = f"{name}@{f}"
        new["sets"][key] = {c: e for c in cats}
        if gem:
            acc = {}
            for l, j, k in e:
                W, wn = wcols(l)
                acc[l] = acc.get(l, 0) + k * ratio[l] * rn[l] * W[:, j] / wn[j]
            radd[key] = {str(l): v.astype(np.float32).tolist() for l, v in sorted(acc.items())}
        info[key] = {"n": len(e), "layers": len(layers), "first": e[:3]}
if gem:
    new["radd"] = radd
new["info"] = {"uni": info, "d_new": D, "d_old": d_old, "B": float(os.environ.get("UNI_B", "0.08")), "bulk_src": bulk_p, "from": str(fin)}
new["rule"] = (f"UNI P1-4: registered failure set of {fin.name} rescaled to N d^2 = 0.08 against the bulk norm (ratio x resnorm); "
               f"R71/R72 = same-layer random draws (default_rng 71/72) at the same dose. " + spec.get("rule", "")[:300])
out.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
print(tag, "wrote", out, {k: v["n"] for k, v in info.items()})
