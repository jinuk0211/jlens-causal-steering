"""UNI P1-3 AM arms (registered 2026-12-19 06:0x KST). From the registered cn arms of a model (cn256 = ordered, lowest AUROC at
tokens 256-512 in the NORM_SAFETY pool; r1_cn256 = its same-layer random set) build, against the AM bulk norm:
  U1 = cn256, R = r1_cn256 (neurons unchanged), U0 = zero-shot draw from the NORM_SAFETY tags with cn256's per-layer counts
  (default_rng(71), without replacement), R2 = same-layer random draw (default_rng(72)); dose d = sqrt(0.08/256) against
  bulk_l = ratio_l (P0b-AM) x the registered resnorm_l; window response tokens 128-640.
Qwen (sets format [l, j, value, 2.0], value = activation shift d * bulk_l / ||w||); Gemma (dirs format: per layer vec = sum of unit
gamma-scaled write directions, norm = bulk_l, arm c = d). Units / conditions / seeds from the registered N-sweep spec. Never overwrites.
Usage: python am_arms_bulk.py q9|g4 CN_ARMS TAGS RATIO_NPZ NSWEEP_SPEC OUT"""
import json, collections, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, cn_p, tags_p, ratio_p, spec_p, out = sys.argv[1:7]
out = Path(out)
if out.exists():
    raise SystemExit(f"{out} exists")
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288),
         "g4": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", 10240)}[m]
gem = m.startswith("g")
B = float(os.environ.get("UNI_B", "0.08"))
D = (B / 256) ** 0.5
D_REG = (0.08 / 256) ** 0.5   # registered cn256 dose: sqrt(0.08/N) x resnorm / ||w|| (arms_cn*.json rule)
y = json.load(open(cn_p)); sp = json.load(open(spec_p)); ratio = np.load(ratio_p)["ratio"]
pool = collections.defaultdict(list)
for r in map(json.loads, open(tags_p)):
    if r["label"] == "NORM_SAFETY":
        pool[int(r["l"])].append(int(r["j"]))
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
parse = lambda s: (int(s.split("/")[0][1:]), int(s.split("/")[1][1:]))
if gem:
    cn = [parse(s) for s in y["neurons"]["cn256"]]; r1 = [parse(s) for s in y["neurons"]["r1_cn256"]]
    rn = {int(l): float(v["norm"]) for l, v in y["dirs"]["cn256"].items()}
else:
    cn = [(int(l), int(j)) for l, j, *_ in y["sets"]["cn256"]]; r1 = [(int(l), int(j)) for l, j, *_ in y["sets"]["r1_cn256"]]
    rn = {}
    for l, j, v, *_ in y["sets"]["cn256"]:
        rn.setdefault(int(l), []).append(abs(v) * W(int(l))[1][int(j)] / D_REG)
    rn = {l: float(np.median(v)) for l, v in rn.items()}
cnt = collections.Counter(l for l, _ in cn)
rng = np.random.default_rng(71)
u0 = [(l, int(j)) for l in sorted(cnt) for j in rng.choice(sorted(pool[l]), size=cnt[l], replace=False)]
rng = np.random.default_rng(72)
r2 = [(l, int(rng.integers(0, MODEL[2]))) for l, _ in cn]
SETS = {"U0": u0, "U1": cn, "R": r1, "R2": r2}
bulk = {l: float(ratio[l] * rn[l]) for l in rn}
z = {k: sp[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer") if k in sp}
z["arms"] = {"base": None}
if gem:
    z["dirs"], z["neurons"] = {}, {}
    for k, ns in SETS.items():
        acc = {}
        for l, j in ns:
            w, wn = W(l); acc[l] = acc.get(l, 0) + w[:, j] / wn[j]
        z["dirs"][k] = {str(l): {"vec": v.astype(np.float32).tolist(), "norm": bulk[l]} for l, v in sorted(acc.items())}
        z["neurons"][k] = [f"L{l}/N{j}" for l, j in ns]
        z["arms"][k] = {"dir": k, "c": D, "t0": 128, "t1": 640}
else:
    z["sets"] = {}
    for k, ns in SETS.items():
        z["sets"][k] = [[l, j, float(D * bulk[l] / W(l)[1][j]), 2.0] for l, j in ns]
        z["arms"][k] = {"set": k, "t0": 128, "t1": 640}
z["info"] = {"uni": {"d": D, "B": B, "bulk_over_resnorm_band": float(np.mean([ratio[l] for l in rn])), "pool": sum(len(v) for v in pool.values()),
                     "per_layer": sorted(cnt.items()), "src": [cn_p, tags_p, ratio_p, spec_p]}}
z["rule"] = "UNI P1-3: U1 = cn256 (ordered), R = r1_cn256, U0 = zero-shot NORM_SAFETY draw with cn256 per-layer counts (rng 71), R2 = same-layer random (rng 72); d = sqrt(" + str(B) + "/256) against bulk = ratio x resnorm; response tokens 128-640"
out.write_text(json.dumps(z))
if not gem:
    print(m, "wrote", out, {k: round(float(np.median([x[2] for x in v])), 4) for k, v in z["sets"].items()})
else:
    print(m, "wrote", out, {k: len(v) for k, v in z["neurons"].items()}, "layers", len(z["dirs"]["U1"]))
