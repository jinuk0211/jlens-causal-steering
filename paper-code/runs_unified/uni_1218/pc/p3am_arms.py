"""UNI P3-AM request-neuron arms (12-21 22:4x KST), a copy of p2am_arms.py with new sets and labels. From p3am_sets.py output (set P with pole signs s,
random R71 / R72, registered resnorm) and the model's UNI AM general-check arms file (units, conditions, seeds and window copied, so the
general check's base rows are reused), write arms Dn (request pole pushed down, eps -1), Up (eps +1), R71, R72 against the AM bulk norm
bulk_l = ratio_l (P0b-AM) x registered resnorm_l, d = sqrt(UNI_B / 256), response tokens 128-640.
Qwen (sets format [l, j, value, 2.0]): Dn = -s d bulk_l / ||w_lj||, Up = +s d bulk_l / ||w_lj||, R71 / R72 = -d bulk_l / ||w_lj|| (the
P2-AD random sign). Gemma (dirs format, as am_arms_bulk.py): per layer vec = sum of eps s unit(gamma_post_ffn * W_down[:, j]) (random:
sum of -unit), norm = bulk_l, arm c = d. Parity: the registered resnorm must equal the resnorm implied by the general check's U1 set.
Never overwrites. Usage: UNI_B=0.16 python p2am_arms.py q4|q9|g4 SETS_JSON RATIO_NPZ GENERAL_CHECK_ARMS OUT"""
import collections, json, os, sys
from pathlib import Path
import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

m, sets_p, ratio_p, gc_p, out = sys.argv[1:6]
out = Path(out)
if out.exists():
    raise SystemExit(f"{out} exists")
MODEL = {"q4": ("Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", 9216), "q9": ("Qwen/Qwen3.5-9B", "c202236235762e1c871ad0ccb60c8ee5ba337b9a", 12288),
         "g4": ("google/gemma-4-E4B-it", "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c", 10240)}[m]
gem = m.startswith("g")
B = float(os.environ["UNI_B"])
D = (B / 256) ** 0.5
S = json.load(open(sets_p, encoding="utf-8"))[m]
gc = json.load(open(gc_p))
ratio = np.load(ratio_p)["ratio"].astype(np.float64)
rn = np.array(S["resnorm"], np.float64)
assert abs(gc["info"]["uni"]["B"] - B) < 1e-9, (gc["info"]["uni"]["B"], B)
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


bulk = ratio * rn
if gem:
    imp = {int(l): float(v["norm"]) / ratio[int(l)] for l, v in gc["dirs"]["U1"].items()}
else:
    imp = {}
    for l, j, v, *_ in gc["sets"]["U1"]:
        imp.setdefault(int(l), []).append(abs(v) * W(int(l))[1][int(j)] / (D * ratio[int(l)]))
    imp = {l: float(np.median(v)) for l, v in imp.items()}
err = max(abs(imp[l] / rn[l] - 1) for l in imp)
print(m, "parity: registered resnorm vs general-check U1 implied, layers", len(imp), "max rel err", f"{err:.2e}")
assert err < 1e-3, err
P = [(int(l), int(j), int(s)) for l, j, s, _ in S["P"]]
R = {r: [(int(l), int(j)) for l, j in S[r]] for r in ("R71", "R72")}
assert len(P) == len(set((l, j) for l, j, _ in P)) == 256
SETS = {"Dn": [(l, j, -s) for l, j, s in P], "Up": [(l, j, s) for l, j, s in P],
        "R71": [(l, j, -1) for l, j in R["R71"]], "R72": [(l, j, -1) for l, j in R["R72"]]}
z = {k: gc[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "window", "pick", "transfer") if k in gc}
z["arms"] = {"base": None}
if gem:
    z["dirs"], z["neurons"] = {}, {}
    for k, ns in SETS.items():
        acc = {}
        for l, j, e in ns:
            w, wn = W(l); acc[l] = acc.get(l, 0) + e * w[:, j] / wn[j]
        z["dirs"][k] = {str(l): {"vec": v.astype(np.float32).tolist(), "norm": float(bulk[l])} for l, v in sorted(acc.items())}
        z["neurons"][k] = [f"L{l}/N{j}" for l, j, _ in ns]
        z["arms"][k] = {"dir": k, "c": D, "t0": 128, "t1": 640}
else:
    z["sets"] = {}
    for k, ns in SETS.items():
        z["sets"][k] = [[l, j, float(e * D * bulk[l] / W(l)[1][j]), 2.0] for l, j, e in ns]
        z["arms"][k] = {"set": k, "t0": 128, "t1": 640}
z["info"] = {"uni": {"lever": "P3-AM request neurons by strong firing", "d": D, "B": B, "parity_max_rel_err": err, "sel": S["info"], "pool": {x: S["pool"][x] for x in ("plus", "minus", "both_dropped")},
                     "per_layer": sorted(collections.Counter(l for l, _, _ in P).items()), "src": [sets_p, ratio_p, gc_p]}}
z["rule"] = (f"UNI P3-AM: request neurons = 256 poles that fire strongly more often in leaks (amcause_1215 candidates, w0_768, leak_more, first 256 distinct); "
             f"Dn = pushed down on the leak-side pole, Up = pushed up, R71 / R72 = same-layer random pushed -d; d = sqrt({B}/256) against bulk = ratio x registered resnorm; "
             f"response tokens 128-640; units, conditions and seeds of {Path(gc_p).name}")
out.write_text(json.dumps(z))
if gem:
    print(m, "wrote", out, {k: len(v) for k, v in z["neurons"].items()}, "layers", {k: len(v) for k, v in z["dirs"].items()})
else:
    print(m, "wrote", out, {k: round(float(np.median(np.abs([x[2] for x in v]))), 4) for k, v in z["sets"].items()},
          "signs Dn +/-", sum(1 for x in z["sets"]["Dn"] if x[2] > 0), sum(1 for x in z["sets"]["Dn"] if x[2] < 0))
