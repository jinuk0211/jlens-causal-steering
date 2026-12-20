import json
import os
import sys
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

W = Path("/home/project-b/LJW/agentbench2/pbg/ana")
WN = np.load("/home/project-b/LJW/agentbench2/cn2/ana/neg4/dict.npz")["wnorm"]
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
mf = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"])
for exp in sys.argv[1:]:
    f = W / "pb" / f"arms_{exp}.json"
    spec = json.loads(f.read_text(encoding="utf-8"))
    if "radd" in spec:
        print(exp, "radd already there")
        continue
    radd, info = {}, {}
    with safe_open(mf, framework="pt") as st:
        cache = {}
        for key, by_cat in spec["sets"].items():
            ent = by_cat[next(iter(by_cat))]
            assert all(by_cat[c] == ent for c in by_cat)
            d = {}
            for l, j, k in ent:
                l, j = int(l), int(j)
                if l not in cache:
                    Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float().numpy()
                    g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()
                    cache[l] = Wd * g[:, None]
                nw = np.linalg.norm(cache[l][:, j])
                assert abs(nw / float(WN[l, j]) - 1) < 0.01, (l, j, nw, float(WN[l, j]))
                d[l] = d.get(l, 0) + float(k) * float(rn[l]) * cache[l][:, j] / nw
            radd[key] = {str(l): v.astype(np.float32).tolist() for l, v in sorted(d.items())}
            info[key] = {str(l): round(float(np.linalg.norm(v)) / float(rn[l]), 3) for l, v in sorted(d.items())}
    spec["radd"] = radd
    spec["info"]["radd_norm_over_resnorm"] = info
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, f)
    print(exp, json.dumps(info)[:300])
