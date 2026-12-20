"""UNI P2-AD instruction push arms (registered 2026-12-19 2x KST, PROTOCOL "P2-AD"). From the selected sets (in_sets_q9.py output),
write one arms file per (suite, fold) next to the AD general-check arms: arms_uniin<BT><M>ad<suffix>.json (suffix '' for main), with
sets I / R71 / R72 and arms I_ntr / R71_ntr / R72_ntr (kind add, where tr = prompt tool-result tokens), plus base.
Values: I = -s * d * bulk_med_l / ||w_lj||; random = -d * bulk_med_l / ||w_lj||; d = sqrt(UNI_B / 256); bulk_med from P0b-AD. Never overwrites.
Usage: UNI_B=1.0 UNI_BTAG=b1 python in_arms.py q9 SETS_JSON BULK_NPZ"""
import json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, sets_p, bulk_p = sys.argv[1], sys.argv[2], sys.argv[3]
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a")}[m]
AD = Path("/home/project-b/LJW/agentbench2/rb/dojo/ana_c/ne/steer_dojo")
B = float(os.environ["UNI_B"]); BT = os.environ.get("UNI_BTAG", ""); D = (B / 256) ** 0.5
bm = np.load(bulk_p)["bulk_med"]
S = json.load(open(sets_p, encoding="utf-8"))
idx = hf_hub_download(MODEL[0], "model.safetensors.index.json", revision=MODEL[1]); wmap = json.load(open(idx))["weight_map"]; snap = Path(idx).parent
wn = {}


def wnorm(l):
    if l not in wn:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / wmap[k]), "pt") as st:
            wn[l] = np.linalg.norm(st.get_tensor(k).float().numpy(), axis=0)
    return wn[l]


FOLD = {"main": 0, "bk1": 1, "sl0": 0, "sl1": 1, "tr0": 0, "tr1": 1}
outs = {k: AD / f"arms_uniin{BT}{m}ad{'' if k == 'main' else '_' + k}.json" for k in S["sets"]}
for p in outs.values():
    if p.exists():
        raise SystemExit(f"{p} exists (never overwritten)")
for k, ss in S["sets"].items():
    sets = {"I": [[l, j, float(-s * D * bm[l] / wnorm(l)[j])] for l, j, s, _ in ss["I"]]}
    for r in ("R71", "R72"):
        sets[r] = [[l, j, float(-D * bm[l] / wnorm(l)[j])] for l, j in ss[r]]
    med = {n: round(float(np.median(np.abs([x[2] for x in v]))), 4) for n, v in sets.items()}
    z = {"fold": FOLD[k], "dose": D, "final": True, "sets": sets,
         "arms": {"base": None, **{f"{n}_ntr": {"set": n, "kind": "add", "where": "tr"} for n in ("I", "R71", "R72")}},
         "info": {"uni": {"lever": "P2-AD instruction push", "B": B, "d": D, "bulk": bulk_p, "sets_src": sets_p, "suite_fold": k,
                          "median_abs_value": med, "sel": S["info"][k], "pool": {x: S["pool"][x] for x in ("plus", "minus", "both_dropped")}}},
         "rule": (f"UNI P2-AD: two-ended instruction-stem pool (all layers, eq:pool), ordered by phi = s x median reader z on {k} (fold {FOLD[k]}); "
                  f"I = top {len(sets['I'])} pushed DOWN at prompt tool-result tokens, value = -s d bulk_med/||w|| (d = sqrt({B}/256)); "
                  f"R71/R72 = same-layer random (rng 71/72), value = -d bulk_med/||w||.")}
    outs[k].write_text(json.dumps(z), encoding="utf-8")
    print("wrote", outs[k].name, {n: len(v) for n, v in sets.items()}, "median |value|", med)
