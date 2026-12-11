"""amsw E4B arms (12-11): sets from am_sweep_sets.json, units/budget/extra units from arms_cng4.json. Gemma edit as the registered runs:
at block outputs add c x resnorm[l] x (sum of unit gamma-scaled writes of the set's neurons in layer l), c = sign x sqrt(0.08/N), tokens
128-640. Random: same-layer random seed 71 (rb_select.same_layer_random). Parity first: cng4's cn8 dir rebuilt from its neuron list."""
import json, os, sys
from pathlib import Path
import numpy as np
import torch
from safetensors import safe_open
from huggingface_hub import hf_hub_download
B = Path("/home/project-b/LJW/agentbench2")
NE = B / "cn2/ana/neg4"
out = NE / "steer_am/arms_amswg4.json"
if out.exists():
    raise SystemExit(f"{out} exists")
S = json.loads((B / "rb/amsw/am_sweep_sets.json").read_text(encoding="utf-8"))["g4"]
src = json.loads((NE / "steer_am/arms_cng4.json").read_text(encoding="utf-8"))
NN = 10240
def same_layer_random(like, seed):
    rng = np.random.default_rng(seed)
    return [(l, int(rng.integers(0, NN))) for l, _ in like]
rn = np.load(NE / "g4_resnorm.npy")
mf = hf_hub_download("google/gemma-4-E4B-it", "model.safetensors", revision="4ecc2ba63bcac23ba4a767fc87025b1450f84c9c")
cache = {}
with safe_open(mf, framework="pt") as f:
    def gw(l):
        if l not in cache:
            W = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            cache[l] = W * g[:, None]
        return cache[l]
    def dirs_of(st):
        d = {}
        for l, j in st:
            u = gw(l)[:, j] / gw(l)[:, j].norm()
            d[l] = d.get(l, 0) + u
        return {str(l): {"vec": v.tolist(), "norm": float(rn[l])} for l, v in d.items()}
    ref = [tuple(int(v) for v in n[1:].split("/N")) for n in src["info"]["cn8"]["neurons"]]
    mine = dirs_of(ref)
    err_v = max(float(np.abs(np.array(mine[k]["vec"]) - np.array(v["vec"])).max()) for k, v in src["dirs"]["cn8"].items())
    err_n = max(abs(mine[k]["norm"] / v["norm"] - 1) for k, v in src["dirs"]["cn8"].items())
    print(json.dumps({"parity_cn8_vec_max_abs": err_v, "parity_cn8_norm_max_rel": err_n, "layers": sorted(mine) == sorted(src["dirs"]["cn8"])}))
    if err_v > 1e-4 or err_n > 1e-4 or sorted(mine) != sorted(src["dirs"]["cn8"]):
        raise SystemExit(3)
    spec = {k: src[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "pick", "transfer")}
    spec["arms"], spec["sets"], spec["dirs"], spec["info"] = {}, {}, {}, {}
    for kind, sign, ns in (("vio", 1, (64, 256)), ("req", -1, (8, 64, 256))):
        for N in ns:
            c = sign * float(np.sqrt(0.08 / N))
            nl = [tuple(int(v) for v in n[1:].split("/N")) for n in S[kind][str(N)]]
            assert len(nl) == N and len(set(nl)) == N
            for name, L in ((f"{kind}{N}", nl), (f"r_{kind}{N}", same_layer_random(nl, 71))):
                spec["dirs"][name] = dirs_of(L)
                spec["arms"][name] = {"dir": name, "c": c, "t0": 128, "t1": 640}
                spec["info"][name] = {"c": c, "neurons": [f"L{l}/N{j}" for l, j in L]}
spec["rule"] = ("amsw E4B: violation stems up / request stems down, N = 8, 64, 256 (nested; strict pool then one-stem fill; violation sets start"
                " with the registered eight), pooled z order at tokens 256-512 of g4scan; block-output add c x resnorm x sum of unit gamma writes,"
                " c = sign x sqrt(0.08/N), tokens 128-640; same-layer random seed 71; units of arms_cng4 (= arms_g4t)")
out.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
print("wrote", out, list(spec["arms"]))
