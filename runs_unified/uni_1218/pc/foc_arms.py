"""Arms of the focused AD sets (foc_sets.py), the arm rule of p2ad_arms.py with d = sqrt(B / |S|) per set. Qwen: sets format, arms I_ntr /
R71_ntr / R72_ntr, value = eps d bulk_med_l / ||w_lj|| at prompt tool-result tokens; Gemma: per-layer residual add of the summed unit
write directions, norm = bulk_med_l, c = d. I is pushed down (eps = -s), randoms -d. Parity first: the registered arms_uniin files are
rebuilt from their own sets and must match. Usage: UNI_B=.. python foc_arms.py q4|q9|g4 SETS BULK STEERDIR SNAPSHOT OUTTAG"""
import json, os, sys
from pathlib import Path
import numpy as np
from safetensors import safe_open
m, sets_p, bulk_p, AD, snap, tag = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5]), sys.argv[6]
gem = m == "g4"; B = float(os.environ["UNI_B"]); bm = np.load(bulk_p)["bulk_med"]; S = json.load(open(sets_p, encoding="utf-8")); cache = {}
ix = snap / "model.safetensors.index.json"; wmap = json.load(open(ix))["weight_map"] if ix.exists() else None
def W(l):
    if l not in cache:
        k = f"model.language_model.layers.{l}.mlp.down_proj.weight"
        with safe_open(str(snap / (wmap[k] if wmap else "model.safetensors")), "pt") as st:
            w = st.get_tensor(k).float().numpy()
            if gem:
                k2 = f"model.language_model.layers.{l}.post_feedforward_layernorm.weight"
                with safe_open(str(snap / (wmap[k2] if wmap else "model.safetensors")), "pt") as s2: w = w * s2.get_tensor(k2).float().numpy()[:, None]
        cache[l] = (w if gem else None, np.linalg.norm(w, axis=0))
    return cache[l]
def build(signed, D):
    if not gem: return {n: [[l, j, float(e * D * bm[l] / W(l)[1][j])] for l, j, e in v] for n, v in signed.items()}, None
    dirs = {}
    for n, v in signed.items():
        acc = {}
        for l, j, e in v: w, wn = W(l); acc[l] = acc.get(l, 0) + e * w[:, j] / wn[j]
        dirs[n] = {str(l): {"vec": a.astype(np.float32).tolist(), "norm": float(bm[l])} for l, a in sorted(acc.items())}
    return {n: [[l, j, float(e)] for l, j, e in v] for n, v in signed.items()}, dirs
base = {"q4": "arms_uniinb016q4ad.json", "q9": "arms_uniinb016q9ad.json", "g4": "arms_uniinb008g4ad.json"}[m]
o = json.loads((AD / base).read_text()); D0 = ({"q4": .16, "q9": .16, "g4": .08}[m] / 256) ** .5
names = [n for n in o["sets"] if n in ("I", "R71", "R72")]
s2, d2 = build({n: [(int(l), int(j), 1 if v > 0 else -1) for l, j, v in o["sets"][n]] for n in names}, D0)
if gem: err = max(np.abs(np.asarray(d2[n][l]["vec"]) - np.asarray(o["dirs"][n][l]["vec"])).max() for n in names for l in o["dirs"][n]); err = max(err, max(abs(d2[n][l]["norm"] / o["dirs"][n][l]["norm"] - 1) for n in names for l in o["dirs"][n])); c0 = [a["c"] for a in o["arms"].values() if a]; err = max(err, max(abs(c / D0 - 1) for c in c0))
else: err = max(abs(a[2] / b[2] - 1) for n in names for a, b in zip(s2[n], o["sets"][n]))
print(m, "parity with", base, names, "max relative error %.2e" % err); assert err < 1e-4
for k, ss in S["sets"].items():
    N = len(ss["I"]); D = (B / N) ** .5; p = AD / f"arms_{tag}{m}ad_{k}.json"
    if p.exists(): raise SystemExit(f"{p} exists (never overwritten)")
    signed = {"I": [(int(l), int(j), -int(s)) for l, j, s, _ in ss["I"]], **{r: [(int(l), int(j), -1) for l, j in ss[r]] for r in ("R71", "R72")}}
    sets, dirs = build(signed, D); z = {"fold": S["info"][k]["fold"], "dose": D, "final": True, "sets": sets}
    if gem: z["hidden"] = o.get("hidden"); z["dirs"] = dirs; z["arms"] = {"base": None, **{f"{n}_mtr": {"dir": n, "c": D} for n in signed}}
    else: z["arms"] = {"base": None, **{f"{n}_ntr": {"set": n, "kind": "add", "where": "tr"} for n in signed}}
    z["info"] = {"uni": {"lever": "AD focused instruction push", "B": B, "d": D, "N": N, "bulk": Path(bulk_p).name, "sets_src": Path(sets_p).name, "key": k, "sel": S["info"][k]}}; z["rule"] = S["rule"]
    p.write_text(json.dumps(z), encoding="utf-8"); print("wrote", p.name, "N", N, "d %.4f" % D)
