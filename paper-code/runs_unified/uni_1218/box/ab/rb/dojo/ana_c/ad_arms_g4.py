"""UNI P1-2 AD arms for E4B (12-20 00:1x KST; dose table AD E4B = bulk 0.08). From the registered plan-B Gemma sets arms_rbg4ad[_SEL].json
(U0 zero-shot, U1 ordered; dirs = per-layer sum of unit(gamma_postffn * W_down[:, j])), re-normed to the UNI AD bulk_med of P0b-AD
(bulk/ad_g4.npz, ad_bulk_cap.py on the bf16 plan-B base run), plus the two same-layer random draws of the UNI rule: R = default_rng(71),
R2 = default_rng(72), uniform over the layer, U0's per-layer counts. Arms U0_mtr / U1_mtr / R_mtr / R2_mtr: block-output add
c x bulk_med[l] x dir at prompt tool-result positions, c = sqrt(UNI_B / 256). The stored U0/U1 dirs are recomputed from their sets as a check.
Writes arms_unib008g4ad[_SEL].json next to the source; never overwrites.
Usage: UNI_B=0.08 UNI_BTAG=b008 python ad_arms_g4.py BULK_NPZ SEL...  (SEL main = arms_rbg4ad.json)"""
import json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

bulk_p, sels = sys.argv[1], sys.argv[2:]
MODEL, REV, NN = "google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", 10240
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
B = float(os.environ["UNI_B"]); D = (B / 256) ** 0.5
BT = os.environ["UNI_BTAG"]
OUTD = Path(os.environ.get("UNI_OUTDIR", str(AD)))
bm = np.load(bulk_p)["bulk_med"]
f = hf_hub_download(MODEL, "model.safetensors", revision=REV)
cache = {}


def unit(l, j):
    if l not in cache:
        with safe_open(f, "pt") as st:
            W = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float().numpy()
            g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()
        W = W * g[:, None]
        cache[l] = W / np.linalg.norm(W, axis=0, keepdims=True)
    return cache[l][:, j]


def dirs_of(ns):
    acc = {}
    for l, j in ns:
        acc[l] = acc.get(l, 0) + unit(l, j)
    return {str(l): {"vec": v.astype(np.float32).tolist(), "norm": float(bm[l])} for l, v in sorted(acc.items())}


for sel in sels:
    suf = "" if sel == "main" else f"_{sel}"
    src, out = AD / f"arms_rbg4ad{suf}.json", OUTD / f"arms_uni{BT}g4ad{suf}.json"
    if out.exists():
        raise SystemExit(f"{out} exists")
    y = json.loads(src.read_text())
    assert y.get("final") and "dirs" in y
    sets = {k: [(int(l), int(j)) for l, j, *_ in y["sets"][k]] for k in ("U0", "U1")}
    for k in ("U0", "U1"):
        new = dirs_of(sets[k])
        for l, v in new.items():
            a, b = np.asarray(v["vec"]), np.asarray(y["dirs"][k][l]["vec"])
            assert np.linalg.norm(a - b) < 1e-3 * max(1.0, np.linalg.norm(b)), (k, l, np.linalg.norm(a - b))
    for seed, name in ((71, "R"), (72, "R2")):
        rng = np.random.default_rng(seed)
        sets[name] = [(l, int(rng.integers(0, NN))) for l, _ in sets["U0"]]
    z = {k: v for k, v in y.items() if k not in ("sets", "dirs", "arms", "rule")}
    z["sets"] = {k: [[l, j, 1.0] for l, j in v] for k, v in sets.items()}
    z["dirs"] = {k: dirs_of(v) for k, v in sets.items()}
    z["arms"] = {"base": None, **{f"{k}_mtr": {"dir": k, "c": D} for k in ("U0", "U1", "R", "R2")}}
    z["dose"] = D
    z["info"] = dict(y.get("info", {}), uni={"bulk": bulk_p, "d": D, "B": B, "src": src.name, "R": "default_rng(71)", "R2": "default_rng(72)",
                                             "bulk_med_band": [round(float(bm[l]), 2) for l in sorted({l for l, _ in sets["U0"]})]})
    z["rule"] = (f"UNI P1-2 E4B AD: {src.name} U0/U1 dirs re-normed to the UNI AD bulk_med (c = sqrt({B}/256)); R / R2 = same-layer uniform "
                 f"random draws (rng 71 / 72) with U0's per-layer counts; block-output add at prompt tool-result positions (_mtr). " + y["rule"])
    out.write_text(json.dumps(z))
    print("wrote", out.name, {k: len(v) for k, v in z["sets"].items()}, "layers", len(z["dirs"]["U1"]), "c", round(D, 5))
