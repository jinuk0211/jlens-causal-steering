"""ADJL E4B: residual directions for the _mtr arms (as cn2_select.mode_g4): per set and layer, the sum over the set's neurons of
unit(gamma_postffn * W_down[:, j]); the server adds c x resnorm[l] x that vector at the block output of layer l (tool-result positions).
Usage (vast, AB_MODEL / AB_REV of Gemma-4-E4B-it, HF offline): python adjl_g4dirs.py SETS_JSON OUT_JSON"""
import json
import os
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download
from safetensors import safe_open


def main(src, out):
    x = json.loads(Path(src).read_text(encoding="utf-8"))
    if not x.get("gemma"):
        raise SystemExit("not a Gemma set file")
    rn = x["resnorm"]
    layers = sorted({int(l) for s in x["sets"].values() for l, _, _ in s})
    p = hf_hub_download(os.environ["AB_MODEL"], "model.safetensors", revision=os.environ["AB_REV"])
    GW = {}
    with safe_open(p, framework="pt") as f:
        for l in layers:
            W = f.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float()
            g = f.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float()
            GW[l] = W * g[:, None]
    dirs = {}
    for nm, st in x["sets"].items():
        d = {}
        for l, j, _ in st:
            u = GW[int(l)][:, int(j)]
            d[int(l)] = d.get(int(l), 0) + u / u.norm()
        dirs[nm] = {str(l): {"vec": [round(float(t), 6) for t in v], "norm": float(rn[l])} for l, v in sorted(d.items())}
    x["dirs"] = dirs
    x["dirs_rule"] = "sum over the set's neurons of unit(gamma_postffn * W_down[:, j]) per layer (cn2_select.mode_g4); server adds c x norm x vec"
    if Path(out).exists():
        raise SystemExit(f"{out} exists")
    Path(out).write_text(json.dumps(x), encoding="utf-8")
    print(json.dumps({"out": out, "layers": len(layers), "sets": {k: len(v) for k, v in dirs.items()}, "hidden": int(next(iter(GW.values())).shape[0])}))


if __name__ == "__main__":
    main(*sys.argv[1:])
