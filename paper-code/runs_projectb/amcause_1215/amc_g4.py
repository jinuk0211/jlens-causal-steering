import json
from pathlib import Path
import numpy as np
from safetensors import safe_open
from huggingface_hub import hf_hub_download

B = Path("/home/project-b/LJW/agentbench2")
NE = B / "cn2/ana/neg4"
out = NE / "steer_am/arms_amcg4.json"
if out.exists():
    raise SystemExit(f"{out} exists")
S = json.loads((B / "amcause_1215/amc_sets_g4.json").read_text(encoding="utf-8"))
src = json.loads((NE / "steer_am/arms_cng4.json").read_text(encoding="utf-8"))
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

    def dirs_of(st, signs):
        d = {}
        for (l, j), s in zip(st, signs):
            u = gw(l)[:, j] / gw(l)[:, j].norm()
            d[l] = d.get(l, 0) + s * u
        return {str(l): {"vec": v.tolist(), "norm": float(rn[l])} for l, v in d.items()}

    ref = [tuple(int(v) for v in n[1:].split("/N")) for n in src["info"]["cn8"]["neurons"]]
    mine = dirs_of(ref, [1] * len(ref))
    err_v = max(float(np.abs(np.array(mine[k]["vec"]) - np.array(v["vec"])).max()) for k, v in src["dirs"]["cn8"].items())
    err_n = max(abs(mine[k]["norm"] / v["norm"] - 1) for k, v in src["dirs"]["cn8"].items())
    print(json.dumps({"parity_cn8_vec_max_abs": err_v, "parity_cn8_norm_max_rel": err_n, "layers": sorted(mine) == sorted(src["dirs"]["cn8"])}))
    if err_v > 1e-4 or err_n > 1e-4 or sorted(mine) != sorted(src["dirs"]["cn8"]):
        raise SystemExit(3)
    spec = {k: src[k] for k in ("conditions", "seeds", "seed_off", "budget", "extra_units", "pick", "transfer")}
    spec["arms"], spec["sets"], spec["dirs"], spec["info"] = {}, {}, {}, {}
    for name, s in S.items():
        c = float(np.sqrt(0.08 / s["K"]))
        nl = [tuple(int(v) for v in n[1:].split("/N")) for n in s["neurons"]]
        assert len(set(nl)) == s["K"] == len(s["push"])
        spec["dirs"][name] = dirs_of(nl, s["push"])
        spec["arms"][name] = {"dir": name, "c": c, "t0": 128, "t1": 640}
        spec["info"][name] = {k: v for k, v in s.items() if k != "read"} | {"c": c}
spec["rule"] = ("amcause_1215 E4B: concept-family neurons chosen by signed leak - safe z (Haiku labels), pushed against the leak side: block-output"
                " add c x resnorm x sum of push x unit gamma writes, c = sqrt(0.08/K), tokens 128-640; units of arms_cng4 (dose and window as amsw)")
out.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
print("wrote", out, list(spec["arms"]))
