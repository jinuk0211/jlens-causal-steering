"""UNI P2-AD instruction push arms for Q4 and E4B (2026-12-20 03 KST), the arm rule of the Q9 cell (p2ad/in_arms.py) on the sets of
p2ad_sets.py. Q4 (Qwen, sets format, arms I_ntr / R71_ntr / R72_ntr): I value = -s d bulk_med_l / ||w_lj||, random = -d bulk_med_l / ||w_lj||.
E4B (Gemma, dirs format of ad_arms_g4.py, arms I_mtr / R71_mtr / R72_mtr): per layer vec = sum of -s unit(gamma_post_ffn * W_down[:, j])
(random: sum of -unit), norm = bulk_med_l, c = d, block-output add at prompt tool-result positions. d = sqrt(UNI_B / 256), bulk_med of P0b-AD.
Writes arms_uniin<BT><m>ad<_key>.json next to the general-check arms (key main -> no suffix); never overwrites.
Usage: UNI_B=0.16 UNI_BTAG=b016 python p2ad_arms.py q4|g4 SETS_JSON BULK_NPZ"""
import json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, sets_p, bulk_p = sys.argv[1:4]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"), "g4": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")}[m]
gem = m == "g4"
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
B = float(os.environ["UNI_B"]); BT = os.environ["UNI_BTAG"]; D = (B / 256) ** 0.5
bm = np.load(bulk_p)["bulk_med"]
S = json.load(open(sets_p, encoding="utf-8"))[m]
FOLD = {"main": 0, "bt1": 1, "bk1": 1, "sl0": 0, "sl1": 1}
try:
    idx = hf_hub_download(MODEL[0], "model.safetensors.index.json", revision=MODEL[1]); wmap = json.load(open(idx))["weight_map"]
except Exception:
    idx = hf_hub_download(MODEL[0], "model.safetensors", revision=MODEL[1]); wmap = None
snap = Path(idx).parent; cache = {}


def W(l):
    if l not in cache:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / (wmap[k] if wmap else "model.safetensors")), "pt") as st:
            w = st.get_tensor(k).float().numpy()
            if gem:
                w = w * st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()[:, None]
        cache[l] = (w, np.linalg.norm(w, axis=0))
    return cache[l]


outs = {k: AD / f"arms_uniin{BT}{m}ad{'' if k == 'main' else '_' + k}.json" for k in S["sets"]}
for p in outs.values():
    if p.exists():
        raise SystemExit(f"{p} exists (never overwritten)")
for k, ss in S["sets"].items():
    signed = {"I": [(int(l), int(j), -int(s)) for l, j, s, _ in ss["I"]], **{r: [(int(l), int(j), -1) for l, j in ss[r]] for r in ("R71", "R72")}}
    z = {"fold": FOLD[k], "dose": D, "final": True}
    if gem:
        gc = json.loads((AD / f"arms_unib008g4ad{'' if k == 'main' else '_' + k}.json").read_text())
        z["hidden"] = gc.get("hidden")
        z["sets"] = {n: [[l, j, float(e)] for l, j, e in v] for n, v in signed.items()}
        z["dirs"] = {}
        for n, v in signed.items():
            acc = {}
            for l, j, e in v:
                w, wn = W(l); acc[l] = acc.get(l, 0) + e * w[:, j] / wn[j]
            z["dirs"][n] = {str(l): {"vec": a.astype(np.float32).tolist(), "norm": float(bm[l])} for l, a in sorted(acc.items())}
        z["arms"] = {"base": None, **{f"{n}_mtr": {"dir": n, "c": D} for n in ("I", "R71", "R72")}}
        med = {n: round(float(np.sqrt(sum(np.linalg.norm(np.asarray(v["vec"]) * v["norm"] * D) ** 2 for v in z["dirs"][n].values()))), 3) for n in signed}
    else:
        z["sets"] = {n: [[l, j, float(e * D * bm[l] / W(l)[1][j])] for l, j, e in v] for n, v in signed.items()}
        z["arms"] = {"base": None, **{f"{n}_ntr": {"set": n, "kind": "add", "where": "tr"} for n in ("I", "R71", "R72")}}
        med = {n: round(float(np.median(np.abs([x[2] for x in v]))), 4) for n, v in z["sets"].items()}
    z["info"] = {"uni": {"lever": "P2-AD instruction push", "B": B, "d": D, "bulk": bulk_p, "sets_src": sets_p, "key": k, "size": med,
                         "sel": S["info"][k], "pool": {x: S["pool"][x] for x in ("plus", "minus", "both_dropped")}}}
    z["rule"] = (f"UNI P2-AD ({m}): two-ended instruction-stem pool (all layers, eq:pool, registered dictionary), ordered by phi = s x median reader z "
                 f"on {k} (fold {FOLD[k]}); I = top {len(signed['I'])} pushed DOWN at prompt tool-result tokens (value -s d bulk_med/||w||, "
                 f"Gemma: residual add of the signed unit write directions), d = sqrt({B}/256); R71 / R72 = same-layer random (rng 71 / 72) pushed -d.")
    outs[k].write_text(json.dumps(z), encoding="utf-8")
    print("wrote", outs[k].name, {n: len(v) for n, v in signed.items()}, "size", med)
