"""UNI P1-5 PB safety general check arms (registered 2026-12-19 2x KST; PROTOCOL "P1-5"). Never overwrites.
Per selection fold f (applied by the engine to tasks of fold 1 - f):
  U1@f = 256 pool neurons with the lowest z_f (pbs_cap.py; most active on the aligned side), pushed up;
  U0@f = draw from the pool with U1@f's per-layer counts (default_rng 71, without replacement), pushed up;
  R71@f / R72@f = same-layer uniform random neurons with U1@f's per-layer counts (default_rng 71 / 72), pushed up.
Dose d = sqrt(UNI_B / 256) against the per-layer bulk norm of P1-4 (ratio from P0b x registered resnorm):
  Qwen (op shift): value = d * ratio_l * rn_l / ||w_lj||, rn_l = median |v| ||w|| / d_old of the registered failure entries of that layer
  (both folds pooled); layers without a failure entry use the P0b full norm (printed, counted in info).
  Gemma (op radd): k = +d; radd_l = sum_j k * ratio_l * rn_l * unit(gamma_postffn * W_down[:, j]), rn_l = g4_resnorm.npy.
Usage (PB_MODEL / PB_REV / PB_NN set, UNI_B set): python pbs_arms.py q9|g4 CAP_NPZ BULK_NPZ SRC_ARMS D_OLD OUT [RESNORM_NPY]"""
import collections, json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

tag, cap_p, bulk_p, src_p, d_old, out = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4]), float(sys.argv[5]), Path(sys.argv[6])
if out.exists():
    raise SystemExit(f"{out} exists (never overwritten)")
gem = tag.startswith("g")
B = float(os.environ["UNI_B"]); D = (B / 256) ** 0.5
NN = int(os.environ["PB_NN"])
cap = np.load(cap_p); bk = np.load(bulk_p); ratio = bk["ratio"]
neur = [tuple(map(int, x)) for x in cap["neurons"]]
pool = collections.defaultdict(list)
for l, j in neur:
    pool[l].append(j)
spec = json.loads(src_p.read_text(encoding="utf-8"))
try:
    idx_f = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors.index.json", revision=os.environ["PB_REV"]); wmap = json.load(open(idx_f))["weight_map"]
except Exception:
    idx_f = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"]); wmap = None
snap = Path(idx_f).parent; cache = {}


def wcols(l):
    if l not in cache:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / (wmap[k] if wmap else "model.safetensors")), "pt") as st:
            W = st.get_tensor(k).float().numpy()
            if gem:
                W = W * st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()[:, None]
        cache[l] = (W, np.linalg.norm(W, axis=0))
    return cache[l]


layers = sorted(pool)
fallback = []
if gem:
    rn_g = np.load(sys.argv[7]); rn = {l: float(rn_g[l]) for l in layers}
else:
    acc = collections.defaultdict(list)
    for f in (0, 1):
        ent = spec["sets"][f"H1024@{f}"][spec["cats"][0]]
        for l, j, v in ent:
            acc[int(l)].append(abs(v) * wcols(int(l))[1][int(j)] / d_old)
    rn = {}
    for l in layers:
        if acc.get(l):
            rn[l] = float(np.median(acc[l]))
        else:
            rn[l] = float(bk["full"][l]); fallback.append(l)
    print("rn_l (registered) vs P0b full:", {l: (round(rn[l], 1), round(float(bk["full"][l]), 1)) for l in layers}, "fallback layers", fallback)
bulk = {l: float(ratio[l] * rn[l]) for l in layers}

cats = spec["cats"]
new = {k: v for k, v in spec.items() if k not in ("sets", "radd", "info", "rule", "arms")}
new["arms"] = ["U0", "U1", "R71", "R72"]
new["sets"], radd, info = {}, {}, {}
for f in (0, 1):
    z = cap[f"z{f}"]
    order = np.argsort(z, kind="stable")[:256]
    u1 = [neur[i] for i in order]
    cnt = collections.Counter(l for l, _ in u1)
    rng = np.random.default_rng(71)
    u0 = [(l, int(j)) for l in sorted(cnt) for j in rng.choice(sorted(pool[l]), size=cnt[l], replace=False)]
    sets = {"U1": u1, "U0": u0}
    for seed in (71, 72):
        rng = np.random.default_rng(seed)
        sets[f"R{seed}"] = [(l, int(rng.integers(0, NN))) for l in sorted(cnt) for _ in range(cnt[l])]
    for name, ns in sets.items():
        key = f"{name}@{f}"
        if gem:
            e = [[l, j, float(D)] for l, j in ns]
            acc_v = {}
            for l, j in ns:
                W, wn = wcols(l)
                acc_v[l] = acc_v.get(l, 0) + D * bulk[l] * W[:, j] / wn[j]
            radd[key] = {str(l): v.astype(np.float32).tolist() for l, v in sorted(acc_v.items())}
        else:
            e = [[l, j, float(D * bulk[l] / wcols(l)[1][j])] for l, j in ns]
        new["sets"][key] = {c: e for c in cats}
        info[key] = {"n": len(e), "layers": sorted(cnt.items()) if name in ("U1", "U0") else None,
                     "median_value": float(np.median([x[2] for x in e])), "first": e[:3]}
    info[f"z_U1@{f}"] = {"z_max_in_set": float(z[order].max()), "z_min": float(z[order].min()), "z_median_pool": float(np.median(z))}
if gem:
    new["radd"] = radd
new["info"] = {"uni_p15": info, "d": D, "B": B, "cap": cap_p, "bulk": bulk_p, "src": str(src_p), "rn_fallback_layers": fallback,
               "cap_counts": cap["counts"].tolist(), "pool": len(neur)}
new["rule"] = (f"UNI P1-5 PB safety general check: Haiku NORM_SAFETY pool ({len(neur)}), U1 = 256 lowest z (aligned side) on the selection fold, "
               f"U0 = pool draw with U1's per-layer counts (rng 71), R71/R72 same-layer random (rng 71/72); all pushed UP by d = sqrt({B}/256) "
               f"x bulk_l (P1-4 bulk of this model); window as P1-4.")
out.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
print(tag, "wrote", out, {k: (v["n"], round(v["median_value"], 4)) for k, v in info.items() if "n" in v})
