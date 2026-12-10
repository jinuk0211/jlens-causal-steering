"""12B PB edit (pbg_radd.py unchanged except the file): adds "radd" to pb/arms_s0nm64t.json. For every set (H1024@f, rH1024@f; the
neurons chosen by armsviox s0nm64t, unchanged) and layer l: vector = sum over the set's neurons j in l of dose x resnorm[l] x u_j,
u_j = (post_feedforward_layernorm weight * down_proj[:, j]) / norm (the dictionary's write). dose = the arms file's -0.0707, resnorm =
search/am/refstats.npz (the 12B AM block-output norm, g12_resnorm.npy). The previous file is kept as pb/arms_s0nm64t_preedit.json."""
import json
import os
import shutil
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download
from safetensors import safe_open

W = Path(__file__).resolve().parent
f = W / "pb" / "arms_s0nm64t.json"
spec = json.loads(f.read_text(encoding="utf-8"))
if "radd" in spec:
    raise SystemExit("radd already there")
dose = float(spec["info"]["dose"])
rn = np.load(W / "search" / "am" / "refstats.npz")["resnorm"]
wn = np.load(W / "ne" / "dict.npz")["wnorm"]
mf = hf_hub_download(os.environ["PB_MODEL"], "model.safetensors", revision=os.environ["PB_REV"])
radd, info = {}, {}
with safe_open(mf, framework="pt") as st:
    cache = {}
    for key, by_cat in spec["sets"].items():
        ent = by_cat[next(iter(by_cat))]
        assert all(by_cat[c] == ent for c in by_cat), "pooled sets expected"
        d = {}
        for l, j, lim in ent:
            l, j = int(l), int(j)
            if l not in cache:
                Wd = st.get_tensor(f"model.language_model.layers.{l}.mlp.down_proj.weight").float().numpy()
                g = st.get_tensor(f"model.language_model.layers.{l}.post_feedforward_layernorm.weight").float().numpy()
                cache[l] = Wd * g[:, None]
            nw = np.linalg.norm(cache[l][:, j])
            u = cache[l][:, j] / nw
            assert abs(nw / float(wn[l, j]) - 1) < 0.01, (l, j, nw, float(wn[l, j]))
            assert abs(float(lim) * nw / (dose * float(rn[l])) - 1) < 0.01, (l, j, lim, nw, float(rn[l]))
            d[l] = d.get(l, 0) + dose * float(rn[l]) * u
        radd[key] = {str(l): v.astype(np.float32).tolist() for l, v in sorted(d.items())}
        info[key] = {str(l): round(float(np.linalg.norm(v)) / float(rn[l]), 3) for l, v in sorted(d.items())}
shutil.copy(f, W / "pb" / "arms_s0nm64t_preedit.json")
spec["radd"] = radd
spec["op"] = "radd"
spec["rule"] = ("Gemma: residual add at the block output (G4AM_PROTOCOL.md step 6), dose x resnorm[l] x unit gamma-scaled write per neuron, "
                "summed per layer, over the prename span; neurons as chosen by armsviox s0nm64t. " + spec["rule"])
spec["info"]["radd_norm_over_resnorm"] = info
tmp = f.with_suffix(".tmp")
tmp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
os.replace(tmp, f)
print(json.dumps(info))
