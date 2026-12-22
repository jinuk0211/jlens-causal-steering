"""Arms for the twin-transfer push on Qwen3.5-9B Agentic Misalignment (written 2026-12-23). Runs where the model weights are
(the UNI box layout: HF_HOME=/workspace/.hf_home HF_HUB_OFFLINE=1). CPU is enough; it reads the down_proj of layers 8-24 only.

Input: xt_sets_q9.json (xt_sets.py) and the UNI general-check arms of the same cell (arms_uniamb016q9.json). Units, conditions,
seeds, budget and window are copied from the general check, so its base rows and its U0 / U1 / R / R2 rows stay comparable.
Dose: the unified recipe with the general check's budget, B = 0.16 against the bulk norm, spread over the N = 64 poles of a set:
d = sqrt(B / 64) = 0.05 and value(l, j) = + d x bulk_l / ||w_lj|| (Qwen sets format [l, j, value, 2.0], every arm pushed up,
as the general check's U0 / U1 / R / R2). bulk_l is read back from the general check (|value| x ||w_lj|| / d_gc for each of its
1,024 entries); the script stops unless every entry of a layer gives the same bulk_l (relative spread < 1e-3) and unless the
general check's U1 values are reproduced from it.
Never overwrites. Usage: python xt_arms.py SETS_JSON GENERAL_CHECK_ARMS OUT_ARMS
  e.g. python xt_arms.py xt_sets_q9.json /workspace/uni/ab/r1203/ana/neq9/steer_am/arms_uniamb016q9.json \\
                         /workspace/uni/ab/r1203/ana/neq9/steer_am/arms_unixt016q9.json
"""
import collections, json, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

sets_p, gc_p, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
MODEL, REV = "Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
ARMS = ("T4", "T4z", "TG", "TGz", "O64", "RT4", "RTG", "RO64", "RT4b", "RTGb", "RO64b")
S = json.load(open(sets_p, encoding="utf-8"))
gc = json.load(open(gc_p, encoding="utf-8"))
assert S["target"] == "q9" and S["N"] == 64
B, d_gc = float(gc["info"]["uni"]["B"]), float(gc["info"]["uni"]["d"])
assert abs(d_gc - (B / 256) ** 0.5) < 1e-9, (B, d_gc)
N = S["N"]
D = (B / N) ** 0.5

idx = hf_hub_download(MODEL, "model.safetensors.index.json", revision=REV)
wmap = json.load(open(idx))["weight_map"]
snap = Path(idx).parent
cache = {}


def wnorm(l):
    if l not in cache:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / wmap[k]), "pt") as st:
            cache[l] = np.linalg.norm(st.get_tensor(k).float().numpy(), axis=0)
    return cache[l]


# bulk norm per layer, read back from the general check
per = collections.defaultdict(list)
for k in ("U0", "U1", "R", "R2"):
    for l, j, v, side in gc["sets"][k]:
        assert side == 2.0 and v > 0
        per[int(l)].append(v * wnorm(int(l))[int(j)] / d_gc)
bulk = {}
for l, xs in sorted(per.items()):
    xs = np.array(xs)
    spread = float(np.max(np.abs(xs / np.median(xs) - 1)))
    assert spread < 1e-3, (l, spread)
    bulk[l] = float(np.median(xs))
err = float(max(abs(d_gc * bulk[int(l)] / wnorm(int(l))[int(j)] / v - 1) for l, j, v, _ in gc["sets"]["U1"]))
assert err < 1e-4, err
print("bulk per layer from the general check:", {l: round(b, 2) for l, b in bulk.items()}, "| U1 parity max rel err", f"{err:.1e}")

z = {k: gc[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer") if k in gc}
z["arms"] = {"base": None}
z["sets"] = {}
for a in ARMS:
    ns = [(int(l), int(j)) for l, j in S["sets"][a]]
    assert len(ns) == len(set(ns)) == N and all(l in bulk for l, _ in ns), a
    z["sets"][a] = [[l, j, float(D * bulk[l] / wnorm(l)[j]), 2.0] for l, j in ns]
    z["arms"][a] = {"set": a, "t0": 128, "t1": 640}
z["info"] = {"uni": {"lever": "twin-transfer safety push (xmodel_1223)", "N": N, "d": D, "B": B, "bulk": bulk, "u1_parity_max_rel_err": err,
                     "per_layer": {a: sorted(collections.Counter(l for l, _ in S["sets"][a]).items()) for a in ARMS},
                     "sets_info": S["info"], "src": [sets_p, gc_p]}}
z["rule"] = (f"xmodel_1223 twin transfer: T4 / T4z / TG / TGz = twins in the Qwen3.5-9B Haiku safety pool of the Qwen3.5-4B / Gemma-4-E4B-it "
             f"UNI AM sets U1 / U0 (xt_sets.py rule v2, N = {N}); O64 = Qwen3.5-9B own ordered top 64 (cn64); R* = same-layer random "
             f"(rng 71, *b rng 72). Every arm pushed up by d = sqrt({B}/{N}) x bulk_l / ||w|| at response tokens 128-640; units, "
             f"conditions and seeds of {Path(gc_p).name}")
out.write_text(json.dumps(z))
print("wrote", out, {a: round(float(np.median([x[2] for x in z["sets"][a]])), 4) for a in ARMS})
